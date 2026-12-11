"""One analysis path shared by the desktop application and command-line replay."""
import threading
import time
from .counter import SquatCounter
from .source import FrameSource,DemoSource
from .config import ROOT

def analyze(kind,config,path=None,camera=0,model=None,stop=None,pause=None,realtime=False,on_event=None):
    stop=stop or threading.Event();pause=pause or threading.Event()
    emit=on_event or (lambda e:None)
    source=pose=None;counter=SquatCounter(config);last_event=0
    active=0;prev=None;frame_count=0;times=[];error=None;paused=False
    try:
        if kind=='demo':source=DemoSource();model_hash='synthetic-no-model'
        else:
            from .pose import PoseService
            pose=PoseService(model or ROOT/'models'/'pose_landmarker_lite.task',config.quality)
            model_hash=pose.model_hash
            source=FrameSource(kind,path,camera)
        emit({'kind':'model','hash':model_hash})
        while not stop.is_set():
            if pause.is_set():
                if not paused:
                    counter.interrupt(counter.last_ts or 0,'用户暂停')
                    for ev in counter.events[last_event:]:emit({'kind':'event','data':ev})
                    last_event=len(counter.events)
                    emit({'kind':'event','data':dict(timestamp_ms=counter.last_ts or 0,event_type='pause',reason='用户暂停')})
                paused=True;prev=None
                stop.wait(.04);continue
            if paused:
                paused=False
                counter.smooth.reset()
            wall=time.perf_counter();item=source.read()
            if item is None:break
            frame,ts,info=item
            if prev is not None:active+=max(0,ts-prev)
            prev=ts
            if info is None:info=pose.infer(frame,ts,reset_side=counter.state=='not_ready')
            rep=counter.update(ts,info['knee'],info['lean'])
            if rep:emit({'kind':'rep','data':rep.to_dict()})
            for ev in counter.events[last_event:]:emit({'kind':'event','data':ev})
            last_event=len(counter.events)
            elapsed=(time.perf_counter()-wall)*1000;times.append(elapsed);frame_count+=1
            packet=dict(frame=frame,ts=ts,pose=info,knee=counter.knee,state=counter.state,hint=counter.hint,
                        total=len(counter.reps),qualified=counter.qualified,interrupted=counter.interrupted,
                        active_ms=active,processing_ms=elapsed,source=kind)
            yield packet
            if realtime and kind!='camera':stop.wait(max(0,1/source.fps-(time.perf_counter()-wall)))
    except Exception as exc:
        import logging
        logging.exception('Analysis failed')
        error=f'{type(exc).__name__}: {exc}'
        emit({'kind':'error','message':error})
    finally:
        counter.interrupt(counter.last_ts or 0,'会话结束' if not error else '输入错误')
        for ev in counter.events[last_event:]:emit({'kind':'event','data':ev})
        if source:source.close()
        if pose:pose.close()
        emit({'kind':'finished','active_ms':active,'error':error,'frames':frame_count,'processing_ms':times})
