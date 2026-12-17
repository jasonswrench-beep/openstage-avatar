# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json,threading,unittest
import gpu54 as gpu,runner12,runtime34 as rt

class Rendering(unittest.TestCase):
    def setUp(self):
        self.base=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(rt,'DATA',self.base))
        gpu.reset()
        self.addCleanup(gpu.reset)
        self.stop=threading.Event()
        self.events=[]

    def test_settings_are_local_and_validated(self):
        self.assertEqual(gpu.preference(),'Automatic')
        for mode in gpu.MODES:
            gpu.save(mode)
            self.assertEqual(gpu.preference(),mode)
        with self.assertRaises(ValueError):gpu.save('different')
        self.assertEqual(gpu.preference(),'CPU only')
        for bad in ('{','"other"','{}','"CPU only"'+' '*600):
            (self.base/'rendering.json').write_text(bad)
            self.assertEqual(gpu.preference(),'Automatic')

    def test_processor_never_probes(self):
        gpu.save('CPU only')
        with patch.object(gpu,'probe',side_effect=AssertionError('hardware used')):
            for kind in gpu.SIZES:
                self.assertEqual(gpu.render(kind,self.stop,self.events.append,str),'cpu')
        codec=gpu.h264('cpu',5)
        if gpu.os.name=='nt':
            self.assertEqual(codec[1],'h264_mf')
            self.assertEqual(codec[codec.index('-hw_encoding')+1],'0')
        else:self.assertEqual(codec[1],'libx264')

    def test_vendor_selection_and_probe_cache(self):
        for vendor in ('nvenc','qsv','amf','cpu'):
            gpu.reset()
            with patch.object(gpu,'probe',side_effect=lambda k,b,c:b==vendor) as probe:
                self.assertEqual(gpu.choose('portrait'),vendor)
                count=probe.call_count
                self.assertEqual(gpu.choose('portrait'),vendor)
                self.assertEqual(probe.call_count,count)
                self.assertEqual(gpu.choose('lesson'),vendor)
                self.assertEqual(probe.call_count,count*2)
                if vendor!='cpu':self.assertEqual(gpu.h264(vendor,5)[1],'h264_'+vendor)

    def test_alpha_is_not_h264(self):
        with patch.object(gpu,'probe',return_value=True) as probe:
            self.assertEqual(gpu.choose('alpha'),'cpu')
            probe.assert_not_called()
            self.assertEqual(gpu.choose('alpha',mode='GPU preferred'),'vulkan')
            probe.assert_called_once_with('alpha','vulkan',None)
        with self.assertRaises(KeyError):gpu.h264('vulkan',5)

    def test_alpha_probe_rejects_missing_transparency(self):
        with patch('gpu54.sp.Popen') as spawn:
            proc=spawn.return_value.__enter__.return_value
            proc.returncode=0
            for value,result in [(255,False),(0,False),(128,True)]:
                proc.communicate.return_value=(bytes([value])*32,b'')
                self.assertEqual(gpu.probe('alpha','vulkan',self.stop),result)

    def test_retry_once_then_avoid_failed_hardware(self):
        calls=[]
        def run(backend):
            calls.append(backend)
            if backend!='cpu':raise gpu.DeviceError('driver failure')
            return 'ok'
        with patch.object(gpu,'probe',side_effect=lambda k,b,c:b=='nvenc'):
            for _ in range(2):
                self.assertEqual(gpu.render('portrait',self.stop,self.events.append,run),'ok')
        self.assertEqual(calls,['nvenc','cpu','cpu'])
        self.assertTrue(any('Retrying' in e for e in self.events))

    def test_cpu_failure_and_unrelated_errors_propagate(self):
        def broken(backend):
            raise OSError('Disk full')
        with patch.object(gpu,'probe',return_value=True),self.assertRaisesRegex(OSError,'Disk full'):
            gpu.render('lesson',self.stop,self.events.append,broken)
        self.assertEqual(len(self.events),1)
        def fail(backend):raise gpu.DeviceError(backend)
        with self.assertRaisesRegex(gpu.DeviceError,'cpu'):
            gpu.render('lesson',self.stop,self.events.append,fail)
        self.assertEqual(len(self.events),3)

    def test_stop_never_retries(self):
        def interrupted(backend):
            self.stop.set()
            raise gpu.DeviceError('cancelled')
        with patch.object(gpu,'probe',return_value=True),self.assertRaises(runner12.Cancelled):
            gpu.render('portrait',self.stop,self.events.append,interrupted)
        self.assertEqual(len(self.events),1)
        with self.assertRaises(runner12.Cancelled):gpu.choose('alpha',self.stop)

    def test_cache_keys_and_compatibility(self):
        import studio20 as studio
        profile=studio.PRESENTERS['Aisyah'][1]
        src=Path('build/v9/listen')
        with patch.object(rt,'tools',return_value={}):
            def key(device,alpha=False):
                return runner12.describe('man',src,profile,1,alpha=alpha,backend=device)[0]
            self.assertEqual(len({key('cpu'),key('nvenc'),key('cpu',True),key('vulkan',True)}),4)
            with self.assertRaises(ValueError):key('nvenc',True)
            with self.assertRaises(ValueError):key('vulkan')

    def test_settings_in_desktop_and_author(self):
        import avatar20,bridge32,workspace41 as ui,tkinter as tk,gpu_ui54
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app=avatar20.Window(root)
        def widgets(w):
            for c in w.winfo_children():
                yield c
                yield from widgets(c)
        for linked in (False,True):
            if linked:
                session=self.base/'avatar-54-2'
                session.mkdir()
                bridge32.attach(app,session)
            self.assertTrue(any(label=='Rendering settings...' for _,label,_,_ in ui.commands(app)))
            w=gpu_ui54.show(app)
            w.withdraw()
            buttons={c['text']:c for c in widgets(w) if isinstance(c,(tk.Radiobutton,tk.Button,ui.ttk.Button))}
            buttons['CPU only'].invoke()
            buttons['Cancel' if not linked else 'Save setting'].invoke()
            self.assertEqual(gpu.preference(),'CPU only' if linked else 'Automatic')
