"""Bounded real-model replay stress test. Writes checkpoints, never claims camera FPS."""
import argparse
import ctypes
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from squat_app.config import Config,ROOT
from squat_app.pipeline import analyze

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seconds',type=float,default=900)
    args=parser.parse_args();start=time.perf_counter();sessions=frames=0;errors=[]
    out=ROOT/'exports'/'stability.json'
    while time.perf_counter()-start<args.seconds:
        events=[]
        for _ in analyze('video',Config(),ROOT/'samples'/'Squats_Wikipedia.webm',on_event=events.append):frames+=1
        final=events[-1];sessions+=1
        if final['error']:errors.append(final['error'])
        result=dict(requested_seconds=args.seconds,elapsed_seconds=round(time.perf_counter()-start,3),
                    completed= time.perf_counter()-start>=args.seconds,sessions=sessions,frames=frames,errors=errors,
                    scope='同一公开样例连续真实模型回放；不是多人准确率或摄像头GUI帧率验证')
        out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        if errors:break
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
