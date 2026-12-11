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
        self.assertEqual(c.filter(held,held,.1,True),(idle,True))
        self.assertEqual(c.filter(held,held,1,True),(idle,False))
        self.assertEqual(c.filter(idle,idle,2,True),(idle,False))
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

    def test_all_four_chords_staggered_through_controller(self):
        for name,anchor,side in [('joystick_l',(0x63,0x20),0x40),('joystick_r',(0x63,0x20),0x50),('scroll_l',(0x40,0x20),0x40),('scroll_r',(0x40,0x20),0x50)]:
            with self.subTest(chord=name), patch.object(s,'PROFILE_CHORD',name), patch.object(s,'PROFILE_CHORD_WINDOW',600):
                f=tc.ControllerTests(); f.setUp()
                try:
                    f.tick()
                    f.bus.pressed.add(anchor)
                    for _ in range(5): f.tick()
                    f.bus.pressed.add((0x61,side+5))
                    for _ in range(5): f.tick()
                    f.bus.pressed.add((0x61,side+4))
                    for _ in range(20): f.tick()
                    self.assertEqual(f.c.profiles.active,'creative')
                    f.bus.pressed.clear(); f.tick()
                    self.assertEqual(f.c.profiles.active,'creative')
                    self.assertEqual(f.mouse.events,[])
                    self.assertEqual(f.keyboard.events,[])
                    f.tick(); self.assertEqual(f.c.profiles.active,'creative')
                finally: f.doCleanups()

    def test_chord_window_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'config.local.toml'
            p.write_text('[profiles]\nchord_window_ms=900')
            self.assertEqual(s.load(d)['PROFILE_CHORD_WINDOW'],900)
            p.write_text('[profiles]\nchord_window_ms=0')
            with self.assertRaises(s.ConfigError): s.load(d)

    def test_longer_window_preserves_single_tap(self):
        c=Chord((0,4,5),.6); idle=[False]*6; c.filter(idle,idle,0,True)
        held=[True,False,False,False,False,False]
        self.assertEqual(c.filter(held,held,.1,True),(idle,False))
        self.assertEqual(c.filter(held,held,.4,True),(idle,False))
        self.assertEqual(c.filter(idle,idle,.5,True),(held,False))
        self.assertEqual(c.filter(idle,idle,.51,True),(idle,False))

    def test_chord_waits_for_unrelated_held_button(self):
        with patch.object(s,'PROFILE_CHORD','joystick_r'), patch.object(s,'PROFILE_CHORD_WINDOW',600):
            f=tc.ControllerTests(); f.setUp()
            try:
                f.tick()
                f.bus.pressed.add((0x61,0x45)); f.tick()
                f.bus.pressed.update({(0x63,0x20),(0x61,0x55),(0x61,0x54)}); f.tick()
                self.assertEqual(f.c.profiles.active,'desktop')
                self.assertEqual(f.c.profiles.pending,'creative')
                f.bus.pressed.remove((0x61,0x45)); f.tick()
                self.assertEqual(f.c.profiles.active,'creative')
                self.assertEqual(f.mouse.events,[(tc.e.EV_KEY,tc.e.BTN_LEFT,1),(tc.e.EV_KEY,tc.e.BTN_LEFT,0)])
                f.bus.pressed.clear(); f.tick()
                self.assertEqual(f.c.profiles.active,'creative')
            finally: f.doCleanups()

    def test_partial_release_rearms(self):
        c=Chord((0,4,5),.6); idle=[False]*6; c.filter(idle,idle,0,True)
        held=[True,False,False,False,True,True]
        self.assertEqual(c.filter(held,held,.1,True),(idle,True))
        partial=held.copy(); partial[5]=False
        self.assertEqual(c.filter(partial,partial,.2,True),(idle,False))
        self.assertEqual(c.filter(held,held,.3,True),(idle,True))
        self.assertEqual(c.filter(idle,idle,.4,True),(idle,False))
        self.assertEqual(c.filter(held,held,.5,True),(idle,True))

    def test_repeat_all_four_chords_through_controller(self):
        for name,anchor,side in [('joystick_l',(0x63,0x20),0x40),('joystick_r',(0x63,0x20),0x50),('scroll_l',(0x40,0x20),0x40),('scroll_r',(0x40,0x20),0x50)]:
            for index in range(3):
                with self.subTest(chord=name,tap=index), patch.object(s,'PROFILE_CHORD',name), patch.object(s,'PROFILE_CHORD_WINDOW',600):
                    f=tc.ControllerTests(); f.setUp()
                    try:
                        f.tick(); combo=[anchor,(0x61,side+5),(0x61,side+4)]
                        f.bus.pressed.update(combo); f.tick()
                        self.assertEqual(f.c.profiles.active,'creative')
                        for expected in ('media','custom','desktop'):
                            f.bus.pressed.remove(combo[index]); f.tick()
                            for _ in range(15): f.tick()
                            f.bus.pressed.add(combo[index]); f.tick(); f.tick()
                            self.assertEqual(f.c.profiles.active,expected)
                        f.bus.pressed.clear(); f.tick()
                        self.assertEqual(f.mouse.events,[]); self.assertEqual(f.keyboard.events,[])
                    finally: f.doCleanups()

    def test_repeat_disconnect_requires_full_release(self):
        c=Chord((0,4,5),.6); idle=[False]*6; held=[True,False,False,False,True,True]
        c.filter(idle,idle,0,True); c.filter(held,held,.1,True)
        partial=held.copy(); partial[5]=False
        c.filter(partial,partial,.2,True)
        self.assertEqual(c.filter(partial,partial,.3,False),(idle,False))
        self.assertEqual(c.filter(held,held,.4,True),(idle,False))
        c.filter(idle,idle,.5,True)
        self.assertEqual(c.filter(held,held,.6,True),(idle,True))

class TuningTests(unittest.TestCase):
    def setUp(self):
        from core.live import tuning, tune
        self.original=tuning()
        self.addCleanup(tune,self.original)

    def test_tuning_changes_pointer_and_wheel(self):
        from core.live import tune
        from core.pointer import Pointer, Wheel
        tune(dict(self.original,max_speed=500,sensitivity=2.0))
        self.assertEqual(abs(Pointer().update(254,s.CENTER_Y,.02)[0]),10)
        self.assertEqual(abs(Wheel().update(1)),2)

    def test_invalid_values_are_atomic(self):
        from core.live import tune,tuning
        for invalid in ({'max_speed':1},dict(self.original,max_speed=True),dict(self.original,sensitivity=float('nan')),dict(self.original,max_speed=500,dead_zone=101),dict(self.original,other=1)):
            with self.assertRaises(ValueError): tune(invalid)
            self.assertEqual(tuning(),self.original)

    def test_dead_zone_respects_current_calibration(self):
        from core.live import tune,tuning
        with patch.object(s,'CENTER_X',15):
            with self.assertRaises(ValueError): tune(dict(self.original,dead_zone=20))
        self.assertEqual(tuning(),self.original)

    def test_socket_acknowledges_tuning_and_rejects_bad_request(self):
        from core.live import request_tune,tuning,tune_command
        from types import SimpleNamespace
        profiles=SimpleNamespace(active='desktop',pending=None)
        with tempfile.TemporaryDirectory() as d:
            live=Live(str(Path(d)/'sock'))
            resets=[]
            def exchange(command):
                replies=[]
                t=threading.Thread(target=lambda:replies.append(request(command,live.path)))
                t.start()
                while t.is_alive(): live.poll(profiles,lambda:resets.append(True)); t.join(.001)
                return replies[0]
            try:
                changed=dict(self.original,max_speed=650)
                self.assertEqual(exchange(tune_command(changed))['tuning'],changed)
                self.assertEqual(resets,[True])
                self.assertTrue(exchange('tune:{"max_speed":0}')['error'])
                self.assertEqual(tuning(),changed)
                self.assertEqual(resets,[True])
                self.assertEqual(exchange('status')['active'],'desktop')
            finally: live.close()


class LiveMappingTests(unittest.TestCase):
    def setUp(self):
        from core.live import mappings, MAPPING_NAMES
        self.original=mappings(vars(s))
        self.addCleanup(lambda: vars(s).update(self.original))
        self.f=tc.ControllerTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.profiles=self.f.c.profiles

    def test_held_mouse_mapping_waits_for_release(self):
        f=self.f; e=tc.e
        f.bus.pressed.add((0x61,0x45)); f.tick()
        self.assertEqual(f.mouse.events[-1],(e.EV_KEY,e.BTN_LEFT,1))
        self.profiles.pending_mapping=dict(self.original,MAP_DUAL_L_RED='right_click')
        f.tick()
        self.assertIsNotNone(self.profiles.pending_mapping)
        self.assertEqual(f.mouse.events,[(e.EV_KEY,e.BTN_LEFT,1)])
        f.bus.pressed.clear(); f.tick()
        self.assertIsNone(self.profiles.pending_mapping)
        self.assertEqual(f.mouse.events[-1],(e.EV_KEY,e.BTN_LEFT,0))
        f.bus.pressed.add((0x61,0x45)); f.tick()
        self.assertEqual(f.mouse.events[-1],(e.EV_KEY,e.BTN_RIGHT,1))

    def test_inactive_profile_mapping_preserves_active(self):
        self.profiles.pending_mapping=dict(self.original,CREATIVE_DUAL_R_RED='ctrl+c')
        self.f.tick()
        self.assertEqual(self.profiles.active,'desktop')
        self.profiles.request_next(); self.f.tick()
        self.assertEqual(self.profiles.active,'creative')
        self.f.bus.pressed.add((0x61,0x55)); self.f.tick()
        self.assertIn((tc.e.EV_KEY,tc.e.KEY_C,1),self.f.keyboard.events)

    def test_mapping_waits_for_raw_press_and_debounce(self):
        f=self.f
        self.profiles.pending_mapping=dict(self.original,MAP_DUAL_L_RED='right_click')
        f.bus.pressed.add((0x61,0x45)); f.c.tick(f.now,.01); f.now+=.01
        self.assertIsNotNone(self.profiles.pending_mapping)
        f.tick(); self.assertIsNotNone(self.profiles.pending_mapping)
        f.bus.pressed.clear(); f.tick(); self.assertIsNone(self.profiles.pending_mapping)

    def test_mapping_validation_is_atomic(self):
        from core.live import validate_mappings
        for bad in ({},dict(self.original,MAP_DUAL_L_RED='arbitrary command'),dict(self.original,MAP_DUAL_L_RED=3),dict(self.original,unexpected='none')):
            with self.assertRaises(ValueError): validate_mappings(bad)
        self.assertEqual(validate_mappings(self.original),self.original)

    def test_socket_queues_mapping_and_rejects_invalid(self):
        from core.live import request_mappings, mappings
        with tempfile.TemporaryDirectory() as d:
            live=Live(str(Path(d)/'sock'))
            try:
                def exchange(fn):
                    results=[]; errors=[]
                    def work():
                        try: results.append(fn())
                        except Exception as exc: errors.append(exc)
                    t=threading.Thread(target=work); t.start()
                    while t.is_alive(): live.poll(self.profiles); t.join(.001)
                    if errors: raise errors[0]
                    return results[0]
                new=dict(self.original,MAP_DUAL_R_RED='ctrl+alt+shift+super+f12')
                self.assertTrue(exchange(lambda:request_mappings(new,live.path))['mapping_queued'])
                self.assertEqual(self.profiles.pending_mapping,new)
                self.assertTrue(exchange(lambda:request('mapping:{}',live.path))['error'])
                self.assertEqual(self.profiles.pending_mapping,new)
                self.f.tick()
                self.assertFalse(exchange(lambda:request('status',live.path))['mapping_pending'])
                self.assertEqual(mappings(vars(s)),new)
            finally: live.close()

    def test_mapping_does_not_override_reserved_switch(self):
        from core.actions import NAMES
        self.profiles.switch=NAMES.index('dual_r_red')
        self.profiles.pending_mapping=dict(self.original,MAP_DUAL_R_RED='right_click')
        self.f.tick()
        self.assertEqual(self.f.c.output.actions[self.profiles.switch],('none',()))
        self.assertEqual(s.MAP_DUAL_R_RED,'right_click')

    def test_latest_mapping_wins_while_held(self):
        f=self.f
        f.bus.pressed.add((0x61,0x45)); f.tick()
        self.profiles.pending_mapping=dict(self.original,MAP_DUAL_L_RED='right_click')
        f.tick()
        self.profiles.pending_mapping=dict(self.original,MAP_DUAL_L_RED='middle_click')
        f.bus.pressed.clear(); f.tick()
        f.bus.pressed.add((0x61,0x45)); f.tick()
        self.assertEqual(f.mouse.events[-1],(tc.e.EV_KEY,tc.e.BTN_MIDDLE,1))

class CalibrationTests(unittest.TestCase):
    def test_lease_expiry_and_token_ownership(self):
        from core.live import CalibrationLease
        lease=CalibrationLease(); token=lease.start(1)
        with self.assertRaises(ValueError): lease.start(1.1)
        with self.assertRaises(ValueError): lease.renew('wrong',1.1)
        lease.end('wrong'); self.assertTrue(lease.active(1.2))
        lease.renew(token,2); self.assertTrue(lease.active(3.9)); self.assertFalse(lease.active(4))
        with self.assertRaises(ValueError): lease.renew(token,4.1)
        token=lease.start(5); lease.end(token); self.assertFalse(lease.active(5))

    def test_stable_calibration(self):
        from core.live import calibration_result
        self.assertEqual(calibration_result([[118,128],[119,127]]*10,[0,254]),([118,128],4))

    def test_unstable_or_edge_calibration(self):
        from core.live import calibration_result
        for samples in ([[118,128]], [[118,128],[140,128]]*10, [[1,128]]*20, [[False,128]]*20):
            with self.subTest(samples=samples), self.assertRaises(ValueError): calibration_result(samples,[0,254])

    def test_diagnostics_socket_and_calibration(self):
        f=tc.ControllerTests(); f.setUp(); self.addCleanup(f.doCleanups); f.tick()
        with tempfile.TemporaryDirectory() as d:
            live=Live(str(Path(d)/'sock'))
            try:
                def command(c):
                    out=[]; t=threading.Thread(target=lambda:out.append(request(c,live.path))); t.start()
                    while t.is_alive(): live.poll(f.c.profiles,controller=f.c,now=f.now); t.join(.001)
                    return out[0]
                r=command('diagnostics'); self.assertEqual(r['diagnostics']['xy'],[118,128]); self.assertFalse(r['diagnostics']['calibrating'])
                r=command('calibrate:start'); token=r['lease']; self.assertTrue(r['diagnostics']['calibrating'])
                self.assertTrue(command('calibrate:renew:wrong')['error']); self.assertFalse(command('calibrate:renew:'+token)['error'])
                self.assertFalse(command('calibrate:end:'+token)['diagnostics']['calibrating'])
            finally: live.close()
