"""Desktop entry point and headless video replay for reproducible evaluation."""
import argparse
import hashlib
import json
import logging
from pathlib import Path
import platform
import sys
import time
from squat_app.config import ROOT,load_config

def parser():
    p=argparse.ArgumentParser(description='MediaPipe深蹲计数与动作反馈系统')
    p.add_argument('--source',choices=['camera','video','demo'],default='camera')
    p.add_argument('--input',type=Path);p.add_argument('--camera',type=int,default=0)
    p.add_argument('--target',type=int,default=10);p.add_argument('--model',type=Path)
    p.add_argument('--config',type=Path);p.add_argument('--database',type=Path)
    p.add_argument('--headless',action='store_true');p.add_argument('--output',type=Path)
    p.add_argument('--annotated',type=Path);p.add_argument('--realtime',action='store_true')
    p.add_argument('--trace',type=Path,help='显式导出逐帧角度供复测，默认不保存')
    return p

def headless(args,config):
    import cv2
    import numpy as np
    from squat_app.pipeline import analyze
    from squat_app.render import video_frame
    from squat_app.storage import Storage,SessionController
    if args.source=='camera':raise ValueError('命令行验证请使用video或demo；摄像头请在桌面应用中操作')
    store=Storage(args.database or ROOT/'data'/'training.sqlite3')
    model=args.model or ROOT/'models'/'pose_landmarker_lite.task'
    digest=hashlib.sha256(model.read_bytes()).hexdigest() if args.source!='demo' and model.exists() else 'synthetic-no-model' if args.source=='demo' else ''
    controller=SessionController(store,config,args.source,args.target,digest);controller.flush()
    events=[];trace_rows=[];valid_frames=0;writer=None;last=None;start=time.perf_counter()
    def accept(ev):
        events.append(ev)
        if ev['kind'] in ('rep','event','finished'):controller.accept(ev)
    try:
        for packet in analyze(args.source,config,args.input,args.camera,args.model,realtime=args.realtime,on_event=accept):
            last=packet
            valid_frames+=packet['pose']['knee'] is not None
            if args.trace:trace_rows.append([packet['ts'],packet['pose']['knee'],packet['knee'],packet['state'],packet['pose']['side']])
            # No raw frames are retained by default. Annotated export is explicit.
            if args.annotated:
                image=video_frame(packet,args.target)
                if writer is None:
                    args.annotated.parent.mkdir(parents=True,exist_ok=True)
                    # Preserve original source timing in exported video.
                    fps=30
                    if args.source=='video':
                        cap=cv2.VideoCapture(str(args.input));fps=cap.get(cv2.CAP_PROP_FPS) or 30;cap.release()
                    writer=cv2.VideoWriter(str(args.annotated),cv2.VideoWriter_fourcc(*'mp4v'),fps,image.size)
                    if not writer.isOpened():raise OSError('无法创建视频输出')
                writer.write(cv2.cvtColor(np.array(image),cv2.COLOR_RGB2BGR))
    finally:
        if writer:writer.release()
    final=next(e for e in reversed(events) if e['kind']=='finished')
    times=final['processing_ms'];wall=time.perf_counter()-start
    result=dict(session_id=controller.id,source=args.source,input=str(args.input) if args.input else None,
        frames=final['frames'],pose_valid_frames=valid_frames,wall_seconds=round(wall,3),analysis_ms_mean=round(float(np.mean(times)),3) if times else None,
        analysis_ms_p95=round(float(np.percentile(times,95)),3) if times else None,
        active_ms=final['active_ms'],repetitions=controller.reps,events=controller.events,error=final['error'],
        config=config.to_dict(),model_hash=digest,environment=dict(python=sys.version,platform=platform.platform(),processor=platform.processor()),
        qualified=sum(r['result']=='qualified' for r in controller.reps))
    dest=args.output or ROOT/'exports'/'last_analysis.json';dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.trace:
        import csv
        args.trace.parent.mkdir(parents=True,exist_ok=True)
        with args.trace.open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.writer(stream);w.writerow(['timestamp_ms','raw_knee','smoothed_knee','state','side']);w.writerows(trace_rows)
    store.export_csv(controller.id,dest.with_suffix('.csv'));store.close()
    print(json.dumps({k:result[k] for k in ('source','frames','wall_seconds','qualified','error')},ensure_ascii=False))
    return 1 if final['error'] else 0

def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    args=parser().parse_args()
    (ROOT/'logs').mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT/'logs'/'application.log',encoding='utf-8',level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(name)s %(message)s')
    try:
        if not 1<=args.target<=999:raise ValueError('目标须在1到999之间')
        config=load_config(args.config)
        if args.headless:return headless(args,config)
        import tkinter as tk
        from squat_app.app import App
        root=tk.Tk();App(root,config,args);root.mainloop();return 0
    except Exception as exc:
        logging.exception('Startup failure')
        if args.headless:print(f'{type(exc).__name__}: {exc}');return 1
        from tkinter import messagebox
        messagebox.showerror('启动失败',str(exc));return 1

if __name__=='__main__':raise SystemExit(main())
