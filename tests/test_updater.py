import hashlib, io, json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from gui import updater as u

class UpdateTests(unittest.TestCase):
    def package(self, extra=None, manifest=None):
        root=Path(__file__).resolve().parents[1]; out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:
            for name in u.FILES: z.writestr(name,(root/name).read_bytes())
            z.writestr('update.json',json.dumps(manifest or {'schema':1,'version':u.installed(root)}))
            if extra: z.writestr(extra,'bad')
        data=out.getvalue(); return data,'sha256:'+hashlib.sha256(data).hexdigest(),u.installed(root)
    def test_valid_package(self): self.assertEqual(set(u.unpack(*self.package())),u.FILES)
    def test_digest(self):
        data,_,tag=self.package()
        with self.assertRaisesRegex(ValueError,'digest'): u.unpack(data,'sha256:'+'0'*64,tag)
    def test_path_traversal(self):
        with self.assertRaisesRegex(ValueError,'contents'): u.unpack(*self.package('../escape'))
    def test_schema(self):
        with self.assertRaisesRegex(ValueError,'manifest'): u.unpack(*self.package(manifest={'schema':2}))
    def test_asset(self):
        tag='v0.7.6'; name='Pi-Deck-Input-'+tag+'-runtime.zip'; url='https://github.com/eyeofbri/Pi-Deck-Input/releases/download/'+tag+'/'+name
        a={'name':name,'digest':'sha256:'+'a'*64,'browser_download_url':url}; obj={'tag_name':tag,'assets':[a]}
        self.assertEqual(u.asset(obj),(url,a['digest']))
        a['digest']=None
        with self.assertRaises(ValueError): u.asset(obj)
    def test_swap_success(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); root=p/'app'; stage=p/'stage'; backup=p/'backup'; root.mkdir(); stage.mkdir(); (root/'old').touch(); (stage/'new').touch()
            with patch.object(u,'ctl'),patch.object(u,'health'): u.swap(stage,root,backup)
            self.assertTrue((root/'new').exists()); self.assertTrue((backup/'old').exists())
    def test_swap_failed_health_restores_old(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); root=p/'app'; stage=p/'stage'; backup=p/'backup'; root.mkdir(); stage.mkdir(); (root/'old').touch(); (stage/'new').touch()
            with patch.object(u,'ctl'),patch.object(u,'health',side_effect=[RuntimeError('failed'),None]):
                with self.assertRaises(RuntimeError): u.swap(stage,root,backup)
            self.assertTrue((root/'old').exists()); self.assertFalse((root/'new').exists())
