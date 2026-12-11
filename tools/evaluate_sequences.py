"""Controlled ablation on independently constructed inputs, not real-person accuracy."""
from pathlib import Path
import json
import sys
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from squat_app.config import Config,ROOT
from squat_app.counter import SquatCounter

def sequence(parts):
    t=0;out=[]
    for a,ms in parts:
        for _ in range(ms//25):out.append((t,a));t+=25
    return out

def run():
    cases={
      'normal':(sequence([(175,500),(140,250),(90,500),(135,300),(175,500)]),1),
      'shallow':(sequence([(175,500),(140,250),(130,500),(150,300),(175,500)]),0),
      'threshold_noise':(sequence([(175,500),(140,250)]+[(a,50) for a in [109,111]*8]+[(135,300),(175,500)]),0),
      'lost_at_bottom':(sequence([(175,500),(140,250),(90,500),(None,500),(175,500)]),0),
    }
    rows=[]
    for name,(data,truth) in cases.items():
        prev=180;baseline=0
        for _,a in data:
            if a is not None:
                if prev>110>=a:baseline+=1
                prev=a
        results=[]
        for conf in (replace(Config(),stand_ms=0,enter_ms=0,bottom_ms=0,rise_ms=0,smooth_tau_ms=0),Config()):
            c=SquatCounter(conf)
            for t,a in data:c.update(t,a)
            c.interrupt(data[-1][0],'结束');results.append(c.qualified)
        rows.append(dict(case=name,expected_qualified=truth,single_threshold=baseline,hysteresis_only=results[0],final=results[1]))
    output=dict(description='构造序列验证，非真实视频性能或泛化准确率',rows=rows)
    (ROOT/'exports').mkdir(exist_ok=True)
    (ROOT/'exports'/'ablation.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(output,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
