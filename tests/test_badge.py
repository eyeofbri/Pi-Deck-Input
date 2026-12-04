import tempfile
import unittest
from pathlib import Path
from gui.profile_badge import Badge, DEFAULT, load, save, label

class BadgeTests(unittest.TestCase):
    def test_initial_and_timeout(self):
        b=Badge()
        self.assertEqual(b.update('desktop',0,DEFAULT),'pi-deck-input')
        self.assertEqual(b.update('creative',1,DEFAULT),'pi-deck-input-2')
        self.assertEqual(b.update('creative',4.49,DEFAULT),'pi-deck-input-2')
        self.assertEqual(b.update('creative',4.5,DEFAULT),'pi-deck-input')
    def test_repeat_resets_timeout(self):
        b=Badge(); b.update('desktop',0,DEFAULT); b.update('creative',1,DEFAULT)
        self.assertEqual(b.update('media',4,DEFAULT),'pi-deck-input-3')
        self.assertEqual(b.update('media',5,DEFAULT),'pi-deck-input-3')
        self.assertEqual(b.update('custom',6,DEFAULT),'pi-deck-input-4')
        self.assertEqual(b.update('desktop',7,DEFAULT),'pi-deck-input-1')
        self.assertEqual(b.update('desktop',10.5,DEFAULT),'pi-deck-input')
    def test_disable_and_offline(self):
        b=Badge(); b.update('desktop',0,DEFAULT); b.update('creative',1,DEFAULT)
        self.assertEqual(b.update('creative',2,dict(DEFAULT,enabled=False)),'pi-deck-input')
        self.assertEqual(b.update('creative',2.1,DEFAULT),'pi-deck-input')
        self.assertEqual(b.update(None,3,DEFAULT),'pi-deck-input')
        self.assertEqual(b.update('custom',4,DEFAULT),'pi-deck-input')
    def test_preferences(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'nested'/'tray.json'; self.assertEqual(load(p),DEFAULT)
            save(False,7,p); self.assertEqual(load(p),{'enabled':False,'duration':7})
            p.write_text('{'); self.assertEqual(load(p),DEFAULT)
            with self.assertRaises(ValueError): save(True,11,p)
    def test_labels(self):
        self.assertEqual([label(p) for p in ('desktop','creative','media','custom')],['1: Desktop','2: Creative','3: Media','4: Custom'])
