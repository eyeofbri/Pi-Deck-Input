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

class LiveSaveTests(unittest.TestCase):
    def test_live_save_and_restart_paths(self):
        import io
        from unittest.mock import patch
        from gui import admin
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cfg=root/'config.local.toml'
            (root/'config.toml').write_text(''); cfg.write_text('')
            with patch.object(admin,'ROOT',root), patch.object(admin,'CFG',cfg), patch.object(admin.os,'geteuid',return_value=0), patch.object(admin.sys,'argv',['admin','save']), patch.object(admin,'request_tune') as live, patch.object(admin.subprocess,'run') as restart:
                with patch.object(admin.sys,'stdin',io.StringIO('[joystick]\nmax_speed=700\n')): admin.run()
                self.assertEqual(s.load(root)['MAX_SPEED'],700)
                self.assertEqual(live.call_args.args[0]['max_speed'],700)
                restart.assert_not_called()
                with patch.object(admin.sys,'stdin',io.StringIO('[joystick]\nmax_speed=700\ninvert_x=false\n')): admin.run()
                restart.assert_called_once()
                self.assertFalse(s.load(root)['INVERT_X'])
                self.assertEqual(live.call_count,1)

    def test_live_unavailable_falls_back_to_restart(self):
        import io
        from unittest.mock import patch
        from gui import admin
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cfg=root/'config.local.toml'
            (root/'config.toml').write_text(''); cfg.write_text('')
            with patch.object(admin,'ROOT',root), patch.object(admin,'CFG',cfg), patch.object(admin.os,'geteuid',return_value=0), patch.object(admin.sys,'argv',['admin','save']), patch.object(admin.sys,'stdin',io.StringIO('[scroll]\nsensitivity=2.0\n')), patch.object(admin,'request_tune',side_effect=TimeoutError), patch.object(admin.subprocess,'run') as restart:
                admin.run()
                restart.assert_called_once()
                self.assertEqual(s.load(root)['SCROLL_SENSITIVITY'],2.0)


class MappingSaveTests(unittest.TestCase):
    def test_mapping_and_tuning_save_live(self):
        import io
        from unittest.mock import patch
        from gui import admin
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cfg=root/'config.local.toml'
            (root/'config.toml').write_text(''); cfg.write_text('')
            with patch.object(admin,'ROOT',root), patch.object(admin,'CFG',cfg), patch.object(admin.os,'geteuid',return_value=0), patch.object(admin.sys,'argv',['admin','save']), patch.object(admin,'request_tune') as live, patch.object(admin,'request_mappings') as mapping, patch.object(admin.subprocess,'run') as restart:
                with patch.object(admin.sys,'stdin',io.StringIO('[mapping]\ndual_l_red="right_click"\n[profile_custom]\njoystick="none"\n[joystick]\nmax_speed=700\n')): admin.run()
                self.assertEqual(mapping.call_args.args[0]['MAP_DUAL_L_RED'],'right_click')
                self.assertEqual(mapping.call_args.args[0]['CUSTOM_JOYSTICK'],'none')
                self.assertEqual(live.call_args.args[0]['max_speed'],700)
                self.assertEqual(s.load(root)['MAP_DUAL_L_RED'],'right_click')
                restart.assert_not_called()

    def test_mapping_unavailable_falls_back_to_restart(self):
        import io
        from unittest.mock import patch
        from gui import admin
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cfg=root/'config.local.toml'
            (root/'config.toml').write_text(''); cfg.write_text('')
            with patch.object(admin,'ROOT',root), patch.object(admin,'CFG',cfg), patch.object(admin.os,'geteuid',return_value=0), patch.object(admin.sys,'argv',['admin','save']), patch.object(admin,'request_tune'), patch.object(admin,'request_mappings',side_effect=TimeoutError), patch.object(admin.subprocess,'run') as restart:
                with patch.object(admin.sys,'stdin',io.StringIO('[mapping]\ndual_l_red="right_click"\n')): admin.run()
                restart.assert_called_once()
                self.assertEqual(s.load(root)['MAP_DUAL_L_RED'],'right_click')

    def test_restore_tuning_preserves_other_edits(self):
        from gui.config_io import restore_tuning_fields
        edited={'max_speed':800,'dead_zone':15,'response_curve':2.5,'sensitivity':2.0,'center_x':120,'joystick':'none'}
        saved={'max_speed':1000,'dead_zone':12,'response_curve':2.0,'sensitivity':1.0}
        fields=[(section,key,lambda k=key:edited[k],old) for section,key,old in [('joystick','max_speed',700),('joystick','dead_zone',10),('joystick','response_curve',1.0),('scroll','sensitivity',.5),('joystick','center_x',118),('mapping','joystick','middle_click')]]
        setters={key:lambda v,k=key:edited.__setitem__(k,v) for key in saved}
        result=restore_tuning_fields(fields,setters,saved)
        self.assertEqual({k:edited[k] for k in saved},saved)
        self.assertEqual({k:old for _,k,_,old in result if k in saved},saved)
        self.assertEqual(edited['center_x'],120)
        self.assertEqual(edited['joystick'],'none')
        self.assertEqual(result[-2:],fields[-2:])
