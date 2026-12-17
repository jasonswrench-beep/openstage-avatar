# SPDX-License-Identifier: Apache-2.0
"""Tests use temporary synthetic data. No installed profile or real session is visited."""
import hashlib,json,os,subprocess as sp,sys,tempfile,threading,time,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import clips46 as clips,projects27 as projects,studio20 as studio,returns40,recovery66 as recovery
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'build/v66'

class Private(unittest.TestCase):
    def setUp(self):
        self.d=Path(self.enterContext(tempfile.TemporaryDirectory(dir=BASE)))
        self.cache=self.d/'Cache'
        self.enterContext(patch.object(studio,'CACHE',self.cache))
        self.r=self.cache/'recovery'
        self.r.mkdir(parents=True)
        self.target=self.r/'Draft_20261215_120000_abcdef1234.osavatar'
        self.job=studio.Job('Synthetic private sentence.',studio.FIRST_HEAD)
    def child(self,args):
        p=sp.Popen(args,stdout=sp.PIPE,text=True,cwd=ROOT)
        def stop():
            if p.poll() is None:p.kill()
            p.wait(timeout=10)
            p.stdout.close()
        self.addCleanup(stop)
        self.assertEqual(p.stdout.readline().strip(),'ready')
        return p
    def test_abrupt_avatar(self):
        code="""
import sys,time,studio20 as s,projects27 as p,recovery66 as r
from pathlib import Path
s.CACHE=Path(sys.argv[1])
portrait=r.Portrait(s.CACHE/'PortraitSessions')
(Path(portrait.name)/'skin.rgb').write_bytes(b'synthetic pixel')
p.save(Path(sys.argv[2]),s.Job('Synthetic private sentence.',s.FIRST_HEAD),protected=True)
print('ready',flush=True)
time.sleep(120)
"""
        p=self.child([sys.executable,'-B','-c',code,self.cache,self.target])
        root=self.cache/'PortraitSessions'
        recovery.sweep_portraits(root)
        self.assertEqual(len(list(root.glob('*/skin.rgb'))),1)
        p.kill()
        p.wait(timeout=15)
        self.assertFalse(zipfile.is_zipfile(self.target))
        self.assertNotIn(self.job.text.encode(),self.target.read_bytes())
        recovery.maintain(self.r)
        recovery.sweep_portraits(root)
        self.assertFalse(list(root.iterdir()))
        self.assertEqual(projects.open_project(self.target).job.script(),self.job.text)
        old=time.time()-8*86400
        os.utime(self.target,(old,old))
        recovery.maintain(self.r)
        self.assertFalse(self.target.exists())
    def test_legacy_and_opt_out(self):
        projects.save(self.target,self.job)
        user=self.r/'Personal.osavatar'
        projects.save(user,self.job)
        original=user.read_bytes()
        other=self.r/'Returns'
        other.mkdir()
        old=other/f'return-{time.time_ns()}-{hashlib.sha256(original).hexdigest()}.osavatar'
        old.write_bytes(original)
        recovery.maintain(self.r)
        self.assertFalse(zipfile.is_zipfile(self.target))
        self.assertFalse(old.exists())
        recent=returns40.recent(other)
        self.assertEqual(len(recent),1)
        self.assertEqual(recent[0].summary()['script'],self.job.text)
        app=SimpleNamespace(recovery_dir=self.r,w=None,cancel_checkpoint=lambda:None,
            recovery_enabled=SimpleNamespace(get=lambda:False),update_project=lambda:None)
        with patch('tkinter.messagebox.askyesno',return_value=False):recovery.setting(app)
        self.assertTrue(self.target.exists())
        with patch('tkinter.messagebox.askyesno',return_value=True):recovery.setting(app)
        self.assertFalse(self.target.exists())
        self.assertFalse(returns40.recent(other))
        self.assertEqual(user.read_bytes(),original)
    def test_protect_failure_does_not_fall_back(self):
        with patch('drafts49.protect',side_effect=OSError('unavailable')):
            with self.assertRaises(OSError):projects.save(self.target,self.job,protected=True)
        self.assertFalse(list(self.r.iterdir()))
    def test_malformed_envelope(self):
        projects.save(self.target,self.job,protected=True)
        raw=bytearray(self.target.read_bytes())
        raw[-1]^=1
        self.target.write_bytes(raw)
        with self.assertRaises((OSError,ValueError)):projects.open_project(self.target)
    def test_forced_stop_and_live_second_window(self):
        exe=BASE/'qa66_sessions.exe'
        (self.d/'.qa66').touch()
        area=self.d/'OpenStage-Avatar-Sessions'
        def sweep():sp.run([exe,self.d],check=True,timeout=10)
        def kill(p):p.kill();p.wait(timeout=10)
        other=self.child([exe,self.d,'avatar-321-654'])
        for i,kind in enumerate(('new','edit','batch','scripts')):
            name=f'avatar-111-{i}'
            parent=self.child([exe,self.d,name])
            folder=area/name
            child=self.child([sys.executable,'-B','-c',
                "import recovery66,sys,time; f=recovery66.attach(sys.argv[1]);print('ready',flush=True);time.sleep(120)",folder])
            if kind=='batch':(folder/'batch').mkdir()
            if kind=='edit':(folder/'input.osavatar').write_bytes(b'fixture')
            kill(parent)
            sweep()
            self.assertTrue((folder/'scripts.json').exists())
            kill(child)
            sweep()
            self.assertFalse(folder.exists())
            self.assertTrue((area/'avatar-321-654/scripts.json').exists())
            print('PASS synthetic lease and forced stop',kind)
        kill(other)
        sweep()
        self.assertEqual(list(area.iterdir()),[])
    def test_all_clip_folders(self):
        import bridge32
        def render(session,job,progress,cancel,description,output):
            p=session/'result'
            p.mkdir()
            (p/('clip.'+output)).write_bytes(b'movie fixture')
            (p/'clip.vtt').write_text('WEBVTT\n')
            projects.save(p/'source.osavatar',job,description=description)
        self.enterContext(patch.object(bridge32,'render',side_effect=render))
        self.enterContext(patch('transparent43.check_green'))
        for kind in ('mp4','webm','project'):
            dest=self.d/kind
            clips.export(self.job,'Every caption',kind,dest,lambda *_:None,threading.Event(),'Private description')
            listing=sorted(p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file())
            print('Clip export',kind,json.dumps(listing))
            private=dest/clips.PRIVATE
            self.assertEqual(projects.open_project(private/'Editable/Clip 01.osavatar').description,'Private description')
            if kind=='project':
                self.assertFalse((dest/clips.SHARE).exists())
                continue
            share=dest/clips.SHARE
            self.assertEqual({p.relative_to(share).as_posix() for p in share.rglob('*') if p.is_file()},
                             {'Clip 01.'+kind,'Captions/Clip 01.vtt','Transcript.txt'})
            for p in share.rglob('*'):
                if p.is_file():
                    self.assertNotIn(str(self.d).encode(),p.read_bytes())
                    self.assertNotIn(b'Private description',p.read_bytes())

if __name__=='__main__':unittest.main()
