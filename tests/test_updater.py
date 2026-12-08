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

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'cache.json'; self.now=1800000000
    def response(self, items=None, headers=None):
        from unittest.mock import MagicMock
        response=MagicMock(); response.__enter__.return_value=response
        response.read.return_value=json.dumps(items or []).encode(); response.headers=headers or {}; return response
    def error(self,code,headers):
        from urllib.error import HTTPError
        return HTTPError(u.DISCOVERY_URL,code,'error',headers,None)
    def test_shared_cache_and_manual_cooldown(self):
        with patch.object(u.urllib.request,'urlopen',return_value=self.response()) as net:
            u.discover('startup',self.path,self.now); u.discover('open',self.path,self.now+10); u.discover('manual',self.path,self.now+30)
            self.assertEqual(net.call_count,1)
            u.discover('manual',self.path,self.now+61); self.assertEqual(net.call_count,2)
            u.discover('open',self.path,self.now+1862); self.assertEqual(net.call_count,3)
    def test_etag_304(self):
        with patch.object(u.urllib.request,'urlopen',return_value=self.response([{'tag_name':'v0.8.2'}],{'ETag':'"test"'})):
            u.discover('open',self.path,self.now)
        with patch.object(u.urllib.request,'urlopen',side_effect=self.error(304,{})) as net:
            state=u.discover('manual',self.path,self.now+61)
            self.assertEqual(net.call_args.args[0].get_header('If-none-match'),'"test"'); self.assertEqual(state['success'],self.now+61); self.assertEqual(len(state['releases']),1)
    def test_rate_limit_reset(self):
        with patch.object(u.urllib.request,'urlopen',side_effect=self.error(403,{'X-RateLimit-Remaining':'0','X-RateLimit-Reset':str(self.now+600)})) as net:
            state=u.discover('manual',self.path,self.now); self.assertEqual(state['retry'],self.now+601)
            u.discover('manual',self.path,self.now+300); self.assertEqual(net.call_count,1)
        with patch.object(u.urllib.request,'urlopen',return_value=self.response()):
            self.assertEqual(u.discover('manual',self.path,self.now+602)['error'],'')
    def test_retry_after(self):
        with patch.object(u.urllib.request,'urlopen',side_effect=self.error(429,{'Retry-After':'900'})):
            self.assertEqual(u.discover('open',self.path,self.now)['retry'],self.now+900)
    def test_offline_preserves_cache(self):
        u.write_json(self.path,{'releases':[{'tag_name':'v0.8.2'}],'success':self.now-3600})
        with patch.object(u.urllib.request,'urlopen',side_effect=OSError('offline')):
            state=u.discover('open',self.path,self.now)
            self.assertEqual(u.candidate(state,(0,8,1)),('v0.8.2',False)); self.assertIn('offline',state['error'])
    def test_lock_prevents_duplicate(self):
        import fcntl
        with open(self.path.with_suffix('.lock'),'a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with patch.object(u.urllib.request,'urlopen') as net:
                u.discover('open',self.path,self.now); net.assert_not_called()
    def test_local_budget(self):
        with patch.object(u.urllib.request,'urlopen',return_value=self.response()) as net:
            for i in range(13): state=u.discover('manual',self.path,self.now+i*61)
            self.assertEqual(net.call_count,12); self.assertIn('budget',state['error'])
    def test_candidate_ready_and_drafts(self):
        tag='v0.8.2'; name='Pi-Deck-Input-'+tag+'-runtime.zip'
        obj={'tag_name':tag,'assets':[{'name':name,'digest':'sha256:'+'a'*64,'browser_download_url':'https://github.com/eyeofbri/Pi-Deck-Input/releases/download/'+tag+'/'+name}]}
        self.assertEqual(u.candidate({'releases':[obj,{'tag_name':'v9.0.0','draft':True}]},(0,8,1)),(tag,True))
        self.assertEqual(u.candidate({'releases':[obj,{'tag_name':'v0.8.3'}]},(0,8,1)),('v0.8.3',False))
        self.assertIsNone(u.candidate({'releases':[obj]},(0,8,2)))
    def test_periodic_respects_interval(self):
        u.write_json(self.path,{'success':self.now-3600})
        with patch.object(u,'preferences',return_value={'hours':24}),patch.object(u.urllib.request,'urlopen') as net:
            u.discover('periodic',self.path,self.now); net.assert_not_called()
    def test_success_exhausted_budget(self):
        with patch.object(u.urllib.request,'urlopen',return_value=self.response(headers={'X-RateLimit-Remaining':'0','X-RateLimit-Reset':str(self.now+300)})):
            self.assertEqual(u.discover('open',self.path,self.now)['retry'],self.now+301)
