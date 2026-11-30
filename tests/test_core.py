import json
import math
import unittest
from simulation.test_environment.generate import scenario, sdf
from storm_copilot.interfaces import Observation, Thrust, geographic, local
from storm_copilot.navigation import Navigator, PID
from storm_copilot.perception import Reporter
from storm_copilot.server import Mission
from storm_copilot.fallback import Fallback


class Contracts(unittest.TestCase):
    def test_seed_reproducibility(self):
        self.assertEqual(scenario(11),scenario(11)); self.assertNotEqual(scenario(11),scenario(12))
    def test_spawn_clearance(self):
        for seed in range(100):
            s=scenario(seed); x,y,_=s['spawn']
            self.assertTrue(all(math.hypot(x-o['x'],y-o['y'])>o['radius']+2 for o in s['buildings']+s['obstacles']))
    def test_sdf(self):
        import xml.etree.ElementTree as ET
        root=ET.fromstring(sdf(scenario(11)))
        self.assertEqual(root.find('world').get('name'),'storm_test')
        self.assertEqual(len(root.findall('.//model[@name="survivor_0"]')),1)
    def test_gps_roundtrip(self):
        self.assertAlmostEqual(local(*geographic(80,40))[0],80,places=6)
        self.assertAlmostEqual(local(*geographic(80,40))[1],40,places=6)
    def test_emergency_latch(self):
        n=Navigator(); n.command('start'); n.command('estop'); n.command('start')
        self.assertEqual(n.state,'emergency_stop')
        self.assertEqual(n.step(Observation(1,0,0,0,0,(30,)*180)),Thrust())
    def test_invalid_sensors_stop(self):
        n=Navigator(); n.command('start')
        self.assertEqual(n.step(Observation(1,float('nan'),0,0,0,())),Thrust())
    def test_bounded_pid(self):
        p=PID(100,1,1,10)
        for i in range(100): self.assertLessEqual(abs(p.update(100,.1)),10)
    def test_dedup_and_coordinates(self):
        r=Reporter(); self.assertIsNotNone(r.add(1,2,.9,'test'))
        self.assertIsNone(r.add(2,2,.8,'test')); self.assertEqual(len(r.reports),1)
        self.assertTrue(-180<r.reports[0]['longitude']<180)
    def test_snapshot_missing_sensor_regression(self):
        m=Mission(Fallback(scenario(11))); m.observation=Observation(0,float('nan'),0,0,0,())
        self.assertIsNone(m.snapshot()['position']); json.dumps(m.snapshot(),allow_nan=False)
    def test_no_truth_in_controller(self):
        import inspect
        source=inspect.getsource(Navigator)
        self.assertNotIn('survivors',source); self.assertNotIn('truth',source)
    def test_path_avoids_occupied(self):
        n=Navigator(); n.occupied={(0,1)}
        route=n.path((0,0),(0,2)); self.assertNotIn((0,1),route); self.assertEqual(route[-1],(0,2))
    def test_return_at_base(self):
        n=Navigator(base=(0,0)); n.command('return')
        self.assertEqual(n.step(Observation(1,0,0,0,0,(30,)*180)),Thrust())
        self.assertEqual(n.state,'complete')

if __name__=='__main__': unittest.main()
