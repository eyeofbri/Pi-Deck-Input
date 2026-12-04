import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from core.live import Live, request
from core.chord import Chord
from core import settings as s
import test_controller as tc

class LiveTests(unittest.TestCase):
    def test_socket_and_pending(self):
        f=tc.ControllerTests(); f.setUp(); self.addCleanup(f.doCleanups)
        with tempfile.TemporaryDirectory() as d:
            live=Live(str(Path(d)/'sock'))
            try:
                result=[]
                t=threading.Thread(target=lambda:result.append(request('next',live.path)))
                t.start()
                while t.is_alive(): live.poll(f.c.profiles); t.join(.001)
                self.assertEqual(result[0]['pending'],'creative')
                f.bus.pressed.add((0x61,0x45)); f.tick()
                self.assertEqual(f.c.profiles.active,'desktop')
                f.bus.pressed.clear(); f.tick()
                self.assertEqual(f.c.profiles.active,'creative')
            finally: live.close()
    def test_chord_consumes_and_cycles_once(self):
        c=Chord((0,4,5)); idle=[False]*6; c.filter(idle,idle,0,True)
        held=[True,False,False,False,True,True]
        self.assertEqual(c.filter(held,held,.1,True),(idle,False))
        self.assertEqual(c.filter(held,held,1,True),(idle,False))
        self.assertEqual(c.filter(idle,idle,2,True),(idle,True))
        self.assertEqual(c.filter(idle,idle,3,True),(idle,False))
    def test_tap_and_hold(self):
        c=Chord((0,4,5)); idle=[False]*6; c.filter(idle,idle,0,True)
        held=[True,False,False,False,False,False]
        self.assertEqual(c.filter(held,held,.1,True),(idle,False))
        self.assertEqual(c.filter(idle,idle,.2,True),(held,False))
        self.assertEqual(c.filter(idle,idle,.3,True),(idle,False))
        c.filter(held,held,1,True)
        self.assertEqual(c.filter(held,held,1.3,True),(held,False))
    def test_disconnect_cancels_chord(self):
        c=Chord((0,4,5)); idle=[False]*6; c.filter(idle,idle,0,True)
        held=[True,False,False,False,True,True]; c.filter(held,held,.1,True)
        self.assertEqual(c.filter(idle,idle,.2,False),(idle,False))
        self.assertEqual(c.filter(idle,idle,.3,True),(idle,False))
    def test_conflicting_settings(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'config.local.toml'; p.write_text('[profiles]\nchord="joystick_r"\nswitch_button="scroll"')
            with self.assertRaises(s.ConfigError): s.load(d)
