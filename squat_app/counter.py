"""Deterministic state machine. Timestamps are source-media milliseconds."""
from dataclasses import dataclass, asdict
import math
from .config import Config
from .geometry import Smoother

STATE_NAMES = {'not_ready':'未就绪','ready':'已就绪','descending':'下蹲','bottom':'底部','ascending':'回升'}
RESULT_NAMES = {'qualified':'达到幅度与节奏要求','insufficient_depth':'幅度不足或底部停留不足','timing_invalid':'节奏不符'}

@dataclass
class Rep:
    rep_index: int
    start_ms: int
    end_ms: int
    duration_ms: int
    min_knee_angle: float
    result: str
    warning_tags: list

    def to_dict(self): return asdict(self)

class SquatCounter:
    def __init__(self, config=None):
        self.config = config or Config()
        self.smooth = Smoother(self.config.smooth_tau_ms)
        self.state = 'not_ready'
        self.last_ts = None
        self.last_good = None
        self.loss_start = None
        self.timers = {}
        self.candidate = None
        self.reps = []
        self.events = []
        self.knee = None
        self.hint = '请侧身站立，保持全身入镜'

    def held(self, key, condition, ts, duration):
        if not condition:
            self.timers.pop(key, None)
            return False
        self.timers.setdefault(key, ts)
        return ts-self.timers[key] >= duration

    @property
    def qualified(self): return sum(r.result=='qualified' for r in self.reps)

    @property
    def interrupted(self): return sum(e['event_type']=='interrupted' for e in self.events)

    def interrupt(self, ts, reason):
        if self.candidate:
            self.events.append({'timestamp_ms':int(ts), 'event_type':'interrupted', 'reason':reason})
        self.candidate = None
        self.state = 'not_ready'
        self.timers.clear()
        self.smooth.reset()
        self.knee = None
        self.last_good = None
        self.loss_start = None

    def update(self, ts, knee, lean=None):
        """Advance on a strictly increasing timestamp. None means unreliable pose."""
        if not math.isfinite(ts) or ts < 0 or (self.last_ts is not None and ts <= self.last_ts):
            raise ValueError('时间戳必须非负且严格递增')
        c = self.config
        gap = self.last_ts is not None and ts-self.last_ts > c.loss_ms
        if gap:
            self.interrupt(ts, '输入帧间隔过长')
        self.last_ts = ts
        valid = knee is not None and math.isfinite(knee) and 0 <= knee <= 180
        if not valid:
            # First invalid frame starts the loss interval. No dwell spans a missing frame.
            if self.loss_start is None: self.loss_start = ts
            self.timers.clear()
            self.smooth.reset()
            self.knee = None
            self.hint = '关键部位未看清，请调整距离或光线'
            if ts-self.loss_start > c.loss_ms:
                self.interrupt(ts,'关键点丢失')
                self.loss_start = ts  # repeated loss cannot emit extra interruptions
            return None
        if self.loss_start is not None and ts-self.loss_start > c.loss_ms:
            self.interrupt(ts,'关键点丢失')
        self.loss_start = None
        self.last_good = ts
        self.knee = a = self.smooth.update(float(knee), ts)
        if self.candidate:
            self.candidate['min_angle'] = min(self.candidate['min_angle'],a)
            if self.held('lean', lean is not None and lean > c.lean_angle, ts,c.lean_ms):
                self.candidate['warnings'].add('躯干前倾观测超过阈值')
        stand = self.held('stand', a >= c.stand_angle, ts,c.stand_ms)
        if self.state == 'not_ready':
            self.hint = '请稳定站立，等待就绪'
            if stand:
                self.state = 'ready';self.timers.clear();self.hint='已就绪，可以下蹲'
        elif self.state == 'ready':
            self.hint = '已就绪，可以下蹲'
            if self.held('enter',a < c.enter_angle,ts,c.enter_ms):
                start = self.timers['enter']
                self.candidate={'start':start,'min_angle':a,'bottom':False,'warnings':set()}
                self.state='descending';self.timers.clear()
        else:
            rep = self.candidate
            if stand:
                duration = int(ts-rep['start'])
                result = ('insufficient_depth' if not rep['bottom'] else
                          'timing_invalid' if not c.min_rep_ms <= duration <= c.max_rep_ms else 'qualified')
                if not c.min_rep_ms <= duration <= c.max_rep_ms: rep['warnings'].add('动作时长不在预设范围')
                completed = Rep(len(self.reps)+1,int(rep['start']),int(ts),duration,round(rep['min_angle'],2),result,sorted(rep['warnings']))
                self.reps.append(completed)
                self.candidate=None;self.state='ready';self.timers.clear()
                self.hint=RESULT_NAMES[result]
                return completed
            if self.state=='descending' and self.held('bottom',a<=c.bottom_angle,ts,c.bottom_ms):
                rep['bottom']=True;self.state='bottom';self.timers.pop('rise',None)
            elif self.state=='bottom' and self.held('rise',a>c.rise_angle,ts,c.rise_ms):
                self.state='ascending'
            elif self.state=='ascending' and a<=c.bottom_angle:
                self.state='bottom';self.timers.pop('rise',None)
            self.hint = '缓慢回到站立' if rep['bottom'] else '继续下蹲，达到设定幅度'
            if ts-rep['start']>c.max_rep_ms: self.hint='本次动作时间较长，请站稳或暂停'
            if rep['warnings']: self.hint=next(iter(sorted(rep['warnings'])))
        return None
