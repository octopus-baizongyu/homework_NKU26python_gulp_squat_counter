"""One-to-one event matching against manually inspected, declared labels."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from squat_app.config import ROOT

def main():
    labels=json.loads((ROOT/'samples'/'side_labels.json').read_text(encoding='utf-8'))
    result=json.loads((ROOT/'exports'/'side_analysis.json').read_text(encoding='utf-8'))
    truth=labels['qualified_return_seconds']
    pred=[r['end_ms']/1000 for r in result['repetitions'] if r['result']=='qualified']
    candidates=sorted((abs(t-p),i,j) for i,t in enumerate(truth) for j,p in enumerate(pred) if abs(t-p)<=.75)
    used_t=set();used_p=set();matches=[]
    for error,i,j in candidates:
        if i not in used_t and j not in used_p:
            used_t.add(i);used_p.add(j);matches.append(dict(manual=truth[i],predicted=pred[j],error=round(error,3)))
    tp=len(matches);fp=len(pred)-tp;fn=len(truth)-tp
    precision=tp/(tp+fp) if tp+fp else 0;recall=tp/(tp+fn) if tp+fn else 0
    evaluation=dict(tp=tp,fp=fp,fn=fn,precision=precision,recall=recall,f1=2*precision*recall/(precision+recall) if precision+recall else 0,
       manual_count=len(truth),predicted_count=len(pred),absolute_count_error=abs(len(pred)-len(truth)),matches=matches,
       limitation='同一开发视频参与了关键点质量阈值调参；仅报告该视频复测一致性，不能解释为独立留出或多人泛化准确率')
    (ROOT/'exports'/'video_evaluation.json').write_text(json.dumps(evaluation,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(evaluation,ensure_ascii=False))
if __name__=='__main__':main()
