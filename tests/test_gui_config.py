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

class PolishTests(unittest.TestCase):
    def test_presets_are_supported(self):
        from gui.config_io import COMMON_ACTIONS
        from core.actions import parse
        for _, entries in COMMON_ACTIONS:
            for _, action in entries: parse(action)
        self.assertTrue({'left_click','right_click','middle_click'} <= {action for _,entries in COMMON_ACTIONS for _,action in entries})
    def test_defaults_ignore_local_overrides(self):
        from gui.config_io import factory_mapping
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'config.toml').write_text('[profile_creative]\ndual_r_red="ctrl+z"\n'); (root/'config.local.toml').write_text('[profile_creative]\ndual_r_red="none"\n')
            self.assertEqual(factory_mapping('profile_creative','dual_r_red',root),'ctrl+z')
            self.assertEqual(factory_mapping('profile_media','dual_r_red',root),'volume_down')
    def test_dirty_reverts_and_other_fields(self):
        from gui.config_io import dirty_fields
        edited=[1,'none']; fields=[('a','b',lambda:edited[0],1),('c','d',lambda:edited[1],'none')]
        self.assertFalse(dirty_fields(fields)); edited[1]='escape'; self.assertTrue(dirty_fields(fields)); edited[0]=2; edited[1]='none'; self.assertTrue(dirty_fields(fields)); edited[0]=1; self.assertFalse(dirty_fields(fields))
    def test_invalid_field_stays_dirty(self):
        from gui.config_io import dirty_fields
        self.assertTrue(dirty_fields([('a','b',lambda:int(''),1)]))
    def test_profile_colors_cover_all_profiles(self):
        from gui.config_io import PROFILE_COLORS
        self.assertEqual(set(PROFILE_COLORS),set(s.PROFILE_NAMES)); self.assertEqual(len(set(PROFILE_COLORS.values())),4)
    def test_summary_allowlists(self):
        from gui.config_io import diagnostic_summary
        text=diagnostic_summary('v0.8.3',dict(s.DEFAULTS,SECRET='private'), 'active', {'active':'creative','secret':'private'}, {'OS':'debian 13','hostname':'private'})
        self.assertIn('0x63',text); self.assertIn('creative',text); self.assertIn('not checked',text); self.assertNotIn('private',text)
    def test_summary_opt_out_and_missing(self):
        from gui.config_io import diagnostic_summary
        self.assertEqual(diagnostic_summary('v0.8.3',{},'',{}, {},False,False),'## Environment\n- Pi-Deck-Input: v0.8.3')
        self.assertIn('Unavailable',diagnostic_summary('v0.8.3',{},'unknown',{},{}))
    def test_logs_only_known_events(self):
        from gui.config_io import safe_log_events
        self.assertEqual(safe_log_events('private hostname\nJoystick: connected\nDual R Red: ctrl+c\nPbHub: I2C error\nJoystick: connected SECRET'),'Joystick: connected\nPbHub: I2C error')
    def test_issue_url_encodes_and_bounds(self):
        from gui.config_io import issue_url
        from urllib.parse import urlparse, parse_qs
        url=issue_url('A & B'); self.assertIn('A & B',parse_qs(urlparse(url).query)['body'][0]); self.assertEqual(issue_url('x'*2000),'https://github.com/eyeofbri/Pi-Deck-Input/issues/new')
    def test_report_export_private(self):
        from gui.config_io import save_report
        import stat
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'report.txt'; p.write_text('old'); p.chmod(0o644); save_report(p,'new'); self.assertEqual(p.read_text(),'new'); self.assertEqual(stat.S_IMODE(p.stat().st_mode),0o600)

class LiveReportTests(unittest.TestCase):
    def test_live_summary_allowlist(self):
        from gui.config_io import diagnostic_summary,issue_url
        live={'active':'desktop','diagnostics':{'devices':{'Joystick':{'state':'connected','errors':2,'secret':'private'}},'xy':[118,128],'center':[118,128],'dead_zone':12,'buttons':[True,False,None,False,False,False],'scroll_activity':5,'secret':'private'}}
        report=diagnostic_summary('v0.8.4',s.DEFAULTS,'active',live,{})
        self.assertIn('Joystick: connected (2 failed polls)',report); self.assertIn('Raw joystick: 118/128',report); self.assertIn('Calibration: 118/128',report); self.assertNotIn('private',report)
        self.assertIn('body=',issue_url(report)); self.assertNotIn('Raw joystick',diagnostic_summary('v0.8.4',s.DEFAULTS,'active',live,{},False,False))

class PortabilityTests(unittest.TestCase):
    def setUp(self):
        from gui import config_io
        self.io=config_io
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.root.joinpath('config.toml').write_bytes((Path(__file__).resolve().parents[1]/'config.toml').read_bytes())
        self.root.joinpath('config.local.toml').write_text('[joystick]\nmax_speed=700\n[profiles]\nactive="creative"\nrgb_enabled=true\n')
        self.current=s.load(self.root)
    def test_complete_export_roundtrip(self):
        p=self.root/'export.toml'; self.io.save_report(p,encode(self.io.portable_config(self.current)))
        self.assertEqual(self.io.import_config(p,self.root),self.current)
        self.assertEqual(p.stat().st_mode & 0o777,0o600)
    def test_partial_import_uses_factory_not_personal(self):
        p=self.root/'partial.toml'; p.write_text('[scroll]\nsensitivity=2.0\n')
        result=self.io.import_config(p,self.root)
        self.assertEqual(result['MAX_SPEED'],1000); self.assertEqual(result['SCROLL_SENSITIVITY'],2.0)
    def test_invalid_imports(self):
        p=self.root/'invalid.toml'
        for text in ('','[unknown]\na=1','[joystick]\nmax_speed=0','[mapping]\njoystick="bogus"','[pbhub]\ndual_r_channel=0','[joystick]\ncenter_x=1'):
            p.write_text(text)
            with self.subTest(text=text),self.assertRaises(ValueError): self.io.import_config(p,self.root)
    def test_oversize_and_encoding(self):
        p=self.root/'invalid.toml'
        for data in (b' '*65537,b'\xff'):
            p.write_bytes(data)
            with self.assertRaises(ValueError): self.io.import_config(p,self.root)
    def test_selective_reset(self):
        result=self.io.reset_values(self.current,self.root,['Pointer & scroll tuning'])
        self.assertEqual(result['MAX_SPEED'],1000); self.assertEqual(result['ACTIVE_PROFILE'],'creative'); self.assertTrue(result['PROFILE_RGB'])
        self.assertEqual(self.current['MAX_SPEED'],700)
    def test_full_reset_and_group_coverage(self):
        from collections import Counter
        keys=Counter((section,key) for group in self.io.RESET_GROUPS.values() for section,names in group for key in names)
        self.assertEqual(keys,Counter((section,key) for section,entries in s.SCHEMA.items() for key in entries))
        self.assertEqual(self.io.reset_values(self.current,self.root,self.io.RESET_GROUPS),self.io.factory_values(self.root))
    def test_reset_cross_validation(self):
        changed=dict(self.current,HUB_ENABLED=False,DUAL_L_ENABLED=False,PROFILE_CHORD='none')
        # Reset hardware while retaining a chord is safe only if the chord's devices are enabled.
        changed.update(PROFILE_CHORD='scroll_l',SCROLL_ENABLED=False)
        with self.assertRaises(ValueError): self.io.reset_values(changed,self.root,['Pointer & scroll tuning'])
    def test_backup_unique_private_and_restorable(self):
        d=self.root/'backups'; a=self.io.backup_config(self.current,d); b=self.io.backup_config(self.current,d)
        self.assertNotEqual(a,b); self.assertEqual(a.stat().st_mode & 0o777,0o600)
        self.assertEqual(d.stat().st_mode & 0o777,0o700)
        self.assertEqual(self.io.import_config(a,self.root),self.current)
    def test_diff(self):
        self.assertEqual(self.io.config_diff(self.current,self.current),'')
        self.assertEqual(self.io.config_diff(self.current,dict(self.current,MAX_SPEED=900)),'joystick.max_speed: 700 → 900')
    def test_projection_both_axes(self):
        for center in (118,128):
            for raw in (0,40,center,200,254):
                a=self.io.calibration_projection(raw,center,(0,254)); b=self.io.calibration_projection(raw,center,(0,254),True)
                self.assertEqual(a,-b)
                self.assertEqual(a>0,raw>center); self.assertEqual(a<0,raw<center)
            self.assertEqual(self.io.calibration_projection(0,center,(0,254)),-1)
            self.assertEqual(self.io.calibration_projection(254,center,(0,254)),1)


class CalibrationRingTests(unittest.TestCase):
    def test_circle_inside_all_axis_limits(self):
        from gui.config_io import calibration_ring_radius, calibration_projection
        for center in ((118,128),(128,128),(50,200)):
            r=calibration_ring_radius(center,12,(0,254))
            self.assertGreater(r,0)
            for c in center:
                for sign in (-1,1):
                    self.assertLessEqual(r,abs(calibration_projection(c+sign*12,c,(0,254))))
        self.assertEqual(calibration_ring_radius((127,127),12,(0,254)),12/127)
    def test_zero_dead_zone(self):
        from gui.config_io import calibration_ring_radius
        self.assertEqual(calibration_ring_radius((118,128),0,(0,254)),0)
