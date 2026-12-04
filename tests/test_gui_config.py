import unittest, tempfile, tomllib
from pathlib import Path
from gui.config_io import encode, validate
from core import settings as s
class GuiConfigTests(unittest.TestCase):
    def test_roundtrip(self):
        data={'profiles':{'active':'custom','rgb_enabled':True},'profile_custom':{'dual_r_red':'ctrl+c'},'joystick':{'max_speed':500}}
        self.assertEqual(tomllib.loads(encode(data)),data)
        values=validate(encode(data),Path(__file__).resolve().parents[1]); self.assertEqual(values['CUSTOM_DUAL_R_RED'],'ctrl+c'); self.assertEqual(values['ACTIVE_PROFILE'],'custom')
    def test_invalid(self):
        with self.assertRaises(s.ConfigError): validate('[profile_custom]\njoystick="bad"',Path(__file__).resolve().parents[1])
