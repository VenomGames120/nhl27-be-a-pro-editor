import sys,unittest,io,tempfile,hashlib
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'editor'))
import updates,slot,league,app
class Release(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d=Path(self.tmp.name)
        p=patch.object(updates,'REPO','example/editor')
        p.start()
        self.addCleanup(p.stop)
    def item(self):
        name='NHL27-Be-a-Pro-Editor-42.1.2-windows.zip'
        return dict(tag_name='v42.1.2',assets=[dict(name=name,size=4,digest='sha256:'+hashlib.sha256(b'test').hexdigest(),browser_download_url='https://github.com/example/editor/releases/download/v42.1.2/'+name)])
    def test_offline_updates(self):
        session=app.Session(None)
        session.update={'new':True}
        with patch.object(updates,'latest',side_effect=ValueError('Unavailable')):
            self.assertEqual(session.dispatch('updates',None)['unavailable'],'Unavailable')
        self.assertIsNone(session.update)
    def test_editor_labels(self):
        import desk
        self.assertEqual(desk.title('AI_PASS_FREQ'),'AI Pass Frequency')
        self.assertEqual(desk.title('BAP_WEEKLY_XP_GAINED_POP_UP'),'Be a Pro Weekly XP Gained Pop Up')
        self.assertEqual(desk.title('GOALIE_SAVE_REACTION_CPU'),'Goalie Save Reaction CPU')
    def test_verified_download(self):
        info=updates.describe(self.item())
        fn=updates.download(info,self.d,lambda *a,**k:io.BytesIO(b'test'))
        self.assertEqual(Path(fn).read_bytes(),b'test')
        self.assertEqual(updates.download(info,self.d),fn)
    def test_corrupt_download(self):
        for b in [b'bad!',b'ba',b'large']:
            with self.assertRaises(ValueError):updates.download(updates.describe(self.item()),self.d,lambda *a,**k:io.BytesIO(b))
            self.assertFalse(list(self.d.iterdir()))
    def test_do_not_replace(self):
        info=updates.describe(self.item())
        (self.d/info['name']).write_bytes(b'keep')
        with self.assertRaises(ValueError):updates.download(info,self.d)
        self.assertEqual((self.d/info['name']).read_bytes(),b'keep')
    def test_foreign_source(self):
        d=self.item()
        d['assets'][0]['browser_download_url']='https://example.org/download'
        with self.assertRaises(ValueError):updates.describe(d)
    def test_metadata(self):
        for key in ('draft','prerelease'):
            with self.assertRaises(ValueError):updates.describe(dict(self.item(),**{key:True}))
        self.assertFalse(updates.describe(dict(tag_name='v'+updates.VERSION))['new'])
        self.assertFalse(updates.describe(dict(tag_name='v0.0.1'))['new'])
        self.assertGreater(updates.version('1.10.0'),updates.version('v1.9.0'))
    def test_checksum(self):
        self.assertEqual(league.checksum(b'123456789'),0x0376e6e7)
        with self.assertRaises(ValueError):league.League(b'bad')
    def test_picker_and_launcher(self):
        root=self.d/'Faceoff Test'
        q=root/'_SaveData/PPSA34063/BeAPro0'
        q.mkdir(parents=True)
        for arg in [root,q.parent.parent,q.parent,q]:self.assertEqual(app.normalize(arg),q.parent)
        self.assertEqual(app.discover(root/'addons/editor'),q.parent)
        s=app.Session(root)
        self.assertEqual(s.dispatch('scan',None)['skip'],['BeAPro0'])
        self.assertFalse(s.call('load','../other')['ok'])
        self.assertFalse(s.call('save',{})['ok'])
    def test_scan_and_stale_selection(self):
        import json
        q=self.d/'PPSA34063/BeAPro0'
        q.mkdir(parents=True)
        info=dict(IsBackup=False,SeasonYear=20261223,PlayerFirstName='Casey',
                  PlayerLastName='Brooks',TeamFullName='Boston',PositionString='LW')
        data={'__SaveLoadMetaData':bytes(16)+json.dumps(info).encode()}
        slot.write_slot(q,data,list(data))
        s=app.Session(q.parent)
        lib=s.dispatch('scan',None)
        self.assertEqual(lib['skip'],[])
        self.assertEqual(lib['slots'][0]['name'],'Casey Brooks')
        with patch.object(app,'Career') as constructor:
            constructor.return_value.guard={'DATA':'abc','INDEX':'xyz'}
            with self.assertRaisesRegex(ValueError,'after scanning'):s.dispatch('load',q.name)
    def test_folder_preference_and_missing_drive(self):
        root=self.d/'Installed'/'_SaveData'/'PPSA34063'
        root.mkdir(parents=True)
        home=self.d/'Installed'/'Tools'/'Editor'
        own=self.d/'Custom é'/'PPSA34063'
        own.mkdir(parents=True)
        with patch.object(app,'PREFS',self.d/'profile'):
            self.assertEqual(app.startup_folder(home),root)
            s=app.Session(root,True)
            with patch.object(app,'pick',return_value=str(own)):
                s.dispatch('scan','pick')
            self.assertEqual(app.startup_folder(home),own)
            own.rename(own.with_name('offline'))
            self.assertIsNone(app.startup_folder(home))
            self.assertTrue(s.dispatch('watch',None)['missing'])
            self.assertFalse(s.call('scan')['ok'])
            own.with_name('offline').rename(own)
            self.assertEqual(app.startup_folder(home),own)
    def test_incomplete_slot_disappears(self):
        root=self.d/'PPSA34063'
        empty=root/'BeAPro16'
        empty.mkdir(parents=True)
        s=app.Session(root)
        self.assertEqual(s.dispatch('scan',None)['skip'],[empty.name])
        empty.rename(root/'inactive')
        self.assertEqual(s.dispatch('watch',None),{})
        self.assertEqual(s.dispatch('watch',None)['folder']['skip'],[])
    def test_display_units(self):
        with patch.object(app,'PREFS',self.d/'prefs'):
            s=app.Session()
            self.assertEqual(s.dispatch('preferences',None)['units'],'imperial')
            s.dispatch('measure','metric')
            self.assertEqual(app.Session().dispatch('preferences',None)['units'],'metric')
            self.assertFalse(s.call('measure','other')['ok'])
            s.dispatch('measure','imperial')
            self.assertEqual(app.Session().dispatch('preferences',None)['units'],'imperial')
            self.assertIsNone(s.current)
    def test_folder_watch(self):
        import json
        root=self.d/'A second user'/'PPSA34063'
        root.mkdir(parents=True)
        s=app.Session(root)
        s.dispatch('scan',None)
        q=root/'BeAPro5'
        q.mkdir()
        meta=dict(IsBackup=False,SeasonYear=20270305,PlayerFirstName='Sam',
                  PlayerLastName='Smith',TeamFullName='Boston',PositionString='G')
        data={'__SaveLoadMetaData':bytes(16)+json.dumps(meta).encode()}
        slot.write_slot(q,data,list(data))
        self.assertEqual(s.dispatch('watch',None),{})
        result=s.dispatch('watch',None)
        self.assertEqual(result['folder']['slots'][0]['name'],'Sam Smith')
        self.assertIsNone(s.current)
        self.assertEqual(s.dispatch('watch',None),{})
        q.rename(root/'gone')
        self.assertEqual(s.dispatch('watch',None),{})
        self.assertFalse(s.dispatch('watch',None)['folder']['slots'])
    def test_slot(self):
        data={'Example':b'abc','Empty':b''}
        slot.write_slot(self.d,data,list(data))
        self.assertEqual(slot.read_slot(self.d),(data,list(data)))
        with self.assertRaises(FileExistsError):slot.write_slot(self.d,data,list(data))
        (self.d/'INDEX').write_bytes(b'bad')
        with self.assertRaises(ValueError):slot.read_slot(self.d)
    def test_compression(self):
        b=b'test'*100000
        frame=slot.lz4_frame_compress(b)
        self.assertEqual(slot.lz4_frame_decompress(frame+b'tail'),(b,len(frame)))
        with self.assertRaises(ValueError):slot.lz4_frame_decompress(frame[:-4])
if __name__=='__main__':unittest.main()
