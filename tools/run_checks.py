import importlib.metadata as metadata
import io
import json
from pathlib import Path
import platform
import sys
import time
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from squat_app.config import ROOT

class RecordedResult(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self.passed=[]
    def addSuccess(self,test):super().addSuccess(test);self.passed.append(test.id())

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    out=ROOT/'exports';out.mkdir(exist_ok=True)
    stream=io.StringIO();start=time.perf_counter()
    result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=RecordedResult).run(unittest.defaultTestLoader.discover(str(ROOT/'tests')))
    record=dict(tests=result.testsRun,passed=result.passed,failures=[(str(t),e) for t,e in result.failures],errors=[(str(t),e) for t,e in result.errors],
                seconds=round(time.perf_counter()-start,3),python=sys.version,os=platform.platform(),versions={k:metadata.version(k) for k in ('mediapipe','opencv-contrib-python','numpy','pillow')})
    (out/'test_results.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'tests.txt').write_text(stream.getvalue(),encoding='utf-8');print(stream.getvalue())
    return 0 if result.wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
