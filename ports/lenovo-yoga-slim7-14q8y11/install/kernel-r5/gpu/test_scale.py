import tempfile
import unittest
import contextlib
import io
from unittest.mock import patch
from pathlib import Path
import json
import scale as g


class Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.base = root
        self.df = root/'df'
        self.dt = root/'dt'
        self.thermal = root/'thermal'
        for d in (self.df,self.dt,self.thermal/'thermal_zone0',self.thermal/'cooling_device0'):
            d.mkdir(parents=True)
        self.patch = patch.multiple(g,DT=self.dt,DF=self.df,THERMAL=self.thermal,REPORT=root/'report',
                                    gpu_check=lambda:None,render=self.render)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.frequencies(g.STEPS)
        (self.df/'governor').write_text('simple_ondemand')
        (self.df/'max_freq').write_text('310000000')
        (self.thermal/'cooling_device0/type').write_text('devfreq-3d00000.gpu')
        (self.thermal/'cooling_device0/cur_state').write_text('0')
        (self.thermal/'thermal_zone0/type').write_text('gpu-1-thermal')
        (self.thermal/'thermal_zone0/temp').write_text('40000')
        self.half = None
        self.hot = None

    def frequencies(self,rates):
        (self.df/'available_frequencies').write_text(' '.join(str(m*g.MHZ) for m in rates))
        (self.thermal/'cooling_device0/max_state').write_text(str(len(rates)-1))
        for m in rates:
            node = self.dt/f'opp-{m*g.MHZ}'
            node.mkdir()
            (node/'opp-hz').write_bytes((m*g.MHZ).to_bytes(8,'big'))
            (node/'opp-supported-hw').write_bytes((31).to_bytes(4,'big'))

    def render(self):
        m = int((self.df/'max_freq').read_text())//g.MHZ
        if m==self.hot:
            (self.thermal/'thermal_zone0/temp').write_text('77000')
        return dict(measured_mhz=m/2 if m==self.half else m, pixel=[0,255,122,255],active_ms=11)

    def ramp(self):
        with patch.object(g.time,'sleep'), contextlib.redirect_stdout(io.StringIO()):
            g.run()

    def limits(self,m):
        self.assertEqual(int((self.df/'max_freq').read_text()),m*g.MHZ)
        self.assertEqual(int((self.df/'min_freq').read_text()),0)
        self.assertEqual((self.df/'governor').read_text(),'simple_ondemand')

    def test_full(self):
        self.ramp()
        self.limits(915)
        self.assertEqual(json.loads(g.REPORT.read_text())['max_mhz'],915)
    def test_acd(self):
        self.half=760
        self.ramp()
        self.limits(572)
    def test_hot(self):
        self.hot=820
        with self.assertRaises(RuntimeError): self.ramp()
        self.limits(310)
    def test_crash(self):
        with patch.object(g,'render',side_effect=TimeoutError), self.assertRaises(TimeoutError): self.ramp()
        self.limits(310)
    def test_invalid(self):
        (self.df/'available_frequencies').write_text('310000000 1850000000')
        with self.assertRaises(RuntimeError): self.ramp()
        self.assertFalse((self.df/'min_freq').exists())
    def test_unsupported(self):
        with self.assertRaises(RuntimeError): g.write_limit('max_freq',1070)
        self.assertEqual(int((self.df/'max_freq').read_text()),310*g.MHZ)

if __name__=='__main__':
    unittest.main()
