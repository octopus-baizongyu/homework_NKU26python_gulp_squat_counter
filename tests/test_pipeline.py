import threading
import unittest
from squat_app.pipeline import analyze
from squat_app.config import Config,ROOT

class PipelineTests(unittest.TestCase):
    def test_demo_uses_real_counter_and_emits_end(self):
        events=[];packets=list(analyze('demo',Config(),on_event=events.append))
        self.assertEqual(len(packets),510)
        reps=[e['data'] for e in events if e['kind']=='rep']
        self.assertEqual(len(reps),3)
        self.assertEqual(sum(r['result']=='qualified' for r in reps),2)
        self.assertEqual(sum(e['kind']=='event' and e['data']['event_type']=='interrupted' for e in events),1)
        self.assertIsNone(events[-1]['error'])
    def test_missing_model_is_recoverable(self):
        events=[];packets=list(analyze('video',Config(),path='missing.mp4',model=ROOT/'missing.task',on_event=events.append))
        self.assertEqual(packets,[]);self.assertIsNotNone(events[-1]['error'])
    def test_stop_releases_and_finishes(self):
        events=[];stop=threading.Event()
        for packet in analyze('demo',Config(),stop=stop,on_event=events.append):
            if packet['ts']>1900:stop.set()
        self.assertEqual(events[-1]['kind'],'finished')
        self.assertTrue(any(e['kind']=='event' for e in events))

if __name__=='__main__':unittest.main()
