"""SQLite persistence: idempotent writes and summaries derived from detail rows."""
import csv
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import uuid

class Storage:
    def __init__(self, path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.lock_stream=self.path.with_suffix(self.path.suffix+'.lock').open('a+b')
        if self.lock_stream.tell()==0:self.lock_stream.write(b'0');self.lock_stream.flush()
        self.lock_stream.seek(0)
        try:
            import os
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.lock_stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.lock_stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            self.lock_stream.close()
            raise OSError('数据库正在由另一个实例使用，请关闭该实例或指定其他数据库') from exc
        self.db=sqlite3.connect(self.path)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS sessions(
          id TEXT PRIMARY KEY,started_at TEXT NOT NULL,ended_at TEXT,
          source_type TEXT NOT NULL,target INTEGER NOT NULL,status TEXT NOT NULL,
          active_ms INTEGER NOT NULL DEFAULT 0,config_json TEXT NOT NULL,model_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS repetitions(
          session_id TEXT REFERENCES sessions(id), rep_index INTEGER,
          start_ms INTEGER,end_ms INTEGER,duration_ms INTEGER,min_knee_angle REAL,
          result TEXT CHECK(result IN ('qualified','insufficient_depth','timing_invalid')),
          warning_tags TEXT NOT NULL,PRIMARY KEY(session_id,rep_index));
        CREATE TABLE IF NOT EXISTS session_events(
          event_id TEXT PRIMARY KEY,session_id TEXT REFERENCES sessions(id),
          timestamp_ms INTEGER,event_type TEXT,reason TEXT);
        ''')
        with self.db:
            self.db.execute("UPDATE sessions SET status='aborted',ended_at=? WHERE status='running'",(self.now(),))

    @staticmethod
    def now():return datetime.now().astimezone().isoformat(timespec='seconds')

    def ensure_session(self, metadata):
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO sessions(id,started_at,source_type,target,status,config_json,model_hash) VALUES(:id,:started_at,:source_type,:target,\'running\',:config_json,:model_hash)',metadata)

    def write(self, sid, reps, events, active_ms, status='running'):
        with self.db:
            for r in reps:
                self.db.execute('INSERT INTO repetitions VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(session_id,rep_index) DO NOTHING',
                    (sid,r['rep_index'],r['start_ms'],r['end_ms'],r['duration_ms'],r['min_knee_angle'],r['result'],json.dumps(r['warning_tags'],ensure_ascii=False)))
            for e in events:
                self.db.execute('INSERT OR IGNORE INTO session_events VALUES(?,?,?,?,?)',
                    (e['event_id'],sid,e['timestamp_ms'],e['event_type'],e['reason']))
            self.db.execute('UPDATE sessions SET active_ms=?,status=?,ended_at=? WHERE id=?',
                (int(active_ms),status,None if status=='running' else self.now(),sid))

    def sessions(self):
        return [dict(r) for r in self.db.execute('''SELECT s.*,
        (SELECT COUNT(*) FROM repetitions r WHERE r.session_id=s.id) total,
        (SELECT COUNT(*) FROM repetitions r WHERE r.session_id=s.id AND result='qualified') qualified,
        (SELECT COUNT(*) FROM session_events e WHERE e.session_id=s.id AND event_type='interrupted') interrupted
        FROM sessions s ORDER BY started_at DESC,rowid DESC''')]

    def details(self,sid):
        reps=[dict(r) for r in self.db.execute('SELECT * FROM repetitions WHERE session_id=? ORDER BY rep_index',(sid,))]
        for r in reps:r['warning_tags']=json.loads(r['warning_tags'])
        return reps

    def export_csv(self,sid,path):
        session=dict(self.db.execute('SELECT * FROM sessions WHERE id=?',(sid,)).fetchone())
        from .counter import RESULT_NAMES
        with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(['会话ID','输入类型','次数序号','开始毫秒','结束毫秒','动作时长毫秒','最小膝角度','主结果','附加提示','配置JSON','模型SHA256'])
            for r in self.details(sid):
                w.writerow([sid,session['source_type'],r['rep_index'],r['start_ms'],r['end_ms'],r['duration_ms'],r['min_knee_angle'],RESULT_NAMES[r['result']],'；'.join(r['warning_tags']),session['config_json'],session['model_hash']])

    def close(self):
        self.db.close()
        self.lock_stream.close()

class SessionController:
    """Keep a full in-memory snapshot for retry or recovery to another directory."""
    def __init__(self,storage,config,source_type,target,model_hash=''):
        self.storage=storage
        self.metadata=dict(id=uuid.uuid4().hex,started_at=Storage.now(),source_type=source_type,target=target,
                           config_json=json.dumps(config.to_dict(),ensure_ascii=False),model_hash=model_hash)
        self.reps=[];self.events=[];self.active_ms=0;self.status='running'
        self.pending=True

    @property
    def id(self):return self.metadata['id']

    def accept(self,event):
        kind=event['kind']
        if kind=='rep': self.reps.append(event['data'])
        elif kind=='event':self.events.append(dict(event['data'],event_id=uuid.uuid4().hex))
        elif kind=='finished':
            self.active_ms=event['active_ms'];self.status='aborted' if event.get('error') else 'completed'
        self.pending=True
        self.flush()

    def flush(self):
        self.storage.ensure_session(self.metadata)
        self.storage.write(self.id,self.reps,self.events,self.active_ms,self.status)
        self.pending=False

    def recovery_json(self,path):
        Path(path).write_text(json.dumps(dict(metadata=self.metadata,reps=self.reps,events=self.events,
            active_ms=self.active_ms,status=self.status),ensure_ascii=False,indent=2),encoding='utf-8')
