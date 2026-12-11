import csv
from dataclasses import replace
import json
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from squat_app.config import Config,load_config
from squat_app.geometry import angle,pixel_point,Smoother
from squat_app.counter import SquatCounter
from squat_app.storage import Storage,SessionController

class Feed:
    def __init__(self,config=None):
        self.counter=SquatCounter(config or Config(smooth_tau_ms=0));self.ts=0
    def hold(self,a,ms,step=25,lean=None):
        # Endpoints are explicit, so 199/200ms is a meaningful boundary test.
        start=self.ts
        for dt in list(range(0,ms,step))+[ms]:
            t=start+dt
            if self.counter.last_ts is None or t>self.counter.last_ts:self.counter.update(t,a,lean)
        self.ts=start+ms+25
        return self
    def ready(self):return self.hold(175,400)
    def full(self,depth=90):return self.hold(140,200).hold(depth,350).hold(135,250).hold(175,400)

class GeometryTests(unittest.TestCase):
    def test_right_angle(self):self.assertAlmostEqual(angle((1,0),(0,0),(0,1)),90)
    def test_straight(self):self.assertAlmostEqual(angle((-1,0),(0,0),(1,0)),180)
    def test_zero_vector(self):self.assertIsNone(angle((0,0),(0,0),(1,1)))
    def test_nan(self):self.assertIsNone(angle((math.nan,0),(0,0),(1,1)))
    def test_aspect_ratio(self):
        self.assertEqual(pixel_point(SimpleNamespace(x=.5,y=.5),640,480),(320,240))
    def test_out_of_frame(self):self.assertIsNone(pixel_point(SimpleNamespace(x=1.2,y=.5),640,480))
    def test_time_smoothing(self):
        a=Smoother(100);a.update(0,0);one=a.update(100,100)
        b=Smoother(100);b.update(0,0);b.update(100,50);two=b.update(100,100)
        self.assertAlmostEqual(one,two)

class CounterTests(unittest.TestCase):
    def test_ten_reps(self):
        f=Feed().ready()
        for _ in range(10):f.full()
        self.assertEqual((len(f.counter.reps),f.counter.qualified),(10,10))
    def test_no_start_without_stand(self):
        f=Feed().hold(90,400).hold(175,400)
        self.assertEqual(len(f.counter.reps),0)
    def test_shallow(self):
        f=Feed().ready().full(130)
        self.assertEqual(f.counter.reps[0].result,'insufficient_depth')
    def test_short_enter(self):
        f=Feed().ready().hold(140,149).hold(175,400)
        self.assertEqual(len(f.counter.reps),0)
    def test_bottom_199(self):
        f=Feed().ready().hold(140,200).hold(90,199).hold(135,250).hold(175,400)
        self.assertEqual(f.counter.qualified,0)
    def test_bottom_200(self):
        f=Feed().ready().hold(140,200).hold(90,200).hold(135,250).hold(175,400)
        self.assertEqual(f.counter.qualified,1)
    def test_repeat_bottom(self):
        f=Feed().ready().hold(140,200).hold(90,350).hold(130,250).hold(90,350).hold(130,250).hold(175,400)
        self.assertEqual(len(f.counter.reps),1)
    def test_short_loss_resumes(self):
        f=Feed().ready().hold(140,200).hold(90,300).hold(None,200).hold(130,250).hold(175,400)
        self.assertEqual((f.counter.qualified,f.counter.interrupted),(1,0))
    def test_long_loss_interrupts_once(self):
        f=Feed().ready().hold(140,200).hold(90,300).hold(None,350).hold(None,1000).hold(175,400)
        self.assertEqual((len(f.counter.reps),f.counter.interrupted),(0,1))
    def test_loss_does_not_satisfy_bottom_hold(self):
        f=Feed().ready().hold(140,200).hold(90,100).hold(None,50).hold(90,100).hold(130,250).hold(175,400)
        self.assertEqual(f.counter.qualified,0)
    def test_gap_interrupts(self):
        f=Feed().ready().hold(140,200);f.ts+=500;f.hold(175,400)
        self.assertEqual(f.counter.interrupted,1)
    def test_stop_interrupts(self):
        f=Feed().ready().hold(140,200);f.counter.interrupt(f.ts,'结束');f.counter.interrupt(f.ts,'重复结束')
        self.assertEqual(f.counter.interrupted,1)
    def test_too_slow(self):
        f=Feed().ready().hold(140,200).hold(90,13000).hold(130,250).hold(175,400)
        self.assertEqual(f.counter.reps[0].result,'timing_invalid')
    def test_lean_warning_not_disqualifier(self):
        f=Feed().ready().hold(140,200).hold(90,600,lean=70).hold(130,250).hold(175,400)
        self.assertEqual(f.counter.qualified,1);self.assertTrue(f.counter.reps[0].warning_tags)
    def test_duplicate_timestamp_rejected(self):
        c=SquatCounter();c.update(0,175)
        with self.assertRaises(ValueError):c.update(0,175)
    def test_noise_does_not_count(self):
        f=Feed().ready()
        for _ in range(10):f.hold(144,50).hold(147,50)
        f.hold(175,400);self.assertEqual(len(f.counter.reps),0)
    def test_config_rejects_invalid_ranges(self):
        with self.assertRaises(ValueError):Config(bottom_angle=170)
        with self.assertRaises(ValueError):Config(loss_ms=-1)
        with self.assertRaises(ValueError):Config(quality=float('nan'))

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'中文路径'/'test.sqlite3'
        self.store=Storage(self.path);self.controller=SessionController(self.store,Config(),'demo',10);self.controller.flush()
    def tearDown(self):self.store.close();self.tmp.cleanup()
    def rep(self):return Feed().ready().full().counter.reps[0].to_dict()
    def test_idempotent_save_and_derived_counts(self):
        e={'kind':'rep','data':self.rep()};self.controller.accept(e);self.controller.flush();self.controller.flush()
        s=self.store.sessions()[0];self.assertEqual((s['total'],s['qualified']),(1,1))
    def test_csv_bom_and_chinese(self):
        self.controller.accept({'kind':'rep','data':self.rep()})
        path=Path(self.tmp.name)/'训练.csv';self.store.export_csv(self.controller.id,path)
        self.assertTrue(path.read_bytes().startswith(b'\xef\xbb\xbf'))
        with path.open(encoding='utf-8-sig') as stream:rows=list(csv.reader(stream))
        self.assertEqual(rows[0][0],'会话ID');self.assertEqual(len(rows),2)
    def test_empty_csv_has_header(self):
        path=Path(self.tmp.name)/'empty.csv';self.store.export_csv(self.controller.id,path)
        self.assertEqual(len(path.read_text(encoding='utf-8-sig').splitlines()),1)
    def test_recover_running(self):
        self.store.close();self.store=Storage(self.path)
        self.assertEqual(self.store.sessions()[0]['status'],'aborted')
    def test_second_instance_cannot_abort_active_session(self):
        with self.assertRaises(OSError):Storage(self.path)
        self.assertEqual(self.store.sessions()[0]['status'],'running')
    def test_failed_save_retains_snapshot(self):
        with patch.object(self.store,'write',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.controller.accept({'kind':'rep','data':self.rep()})
        self.assertTrue(self.controller.pending);self.assertEqual(len(self.controller.reps),1)
        self.controller.flush();self.assertFalse(self.controller.pending)
        self.assertEqual(self.store.sessions()[0]['total'],1)
    def test_transaction_rolls_back(self):
        a=self.rep();bad=dict(a,rep_index=2,result='bad')
        with self.assertRaises(Exception):self.store.write(self.controller.id,[a,bad],[],100)
        self.assertEqual(self.store.details(self.controller.id),[])

if __name__=='__main__':unittest.main()
