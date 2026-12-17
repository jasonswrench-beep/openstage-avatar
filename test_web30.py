# SPDX-License-Identifier: Apache-2.0
import base64,json,re,threading,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import web30,studio20,runner12,projects27

class OfflineExport(unittest.TestCase):
    def setUp(self):
        self.tmp=Path(self.enterContext(TemporaryDirectory()))
        self.event=threading.Event()
        self.src=Path('Examples/Active_Listening.osavatar')
        self.doc=projects27.open_project(self.src)
        self.meta=runner12.validate(self.doc.job.recording.folder)[0]
        self.video=self.tmp/'test.mp4'
        self.target=self.tmp/'player.html'

    def test_times(self):
        data=web30.lesson_data(self.doc.deck,self.meta)
        self.assertEqual([round(c['start']*30) for c in data['chapters']],[0,120,236,346,471])
        self.assertEqual(data['vtt'].count('-->'),5)
        self.assertIn('00:00:03.990 --> 00:00:07.665',data['vtt'])
        self.assertEqual(web30.vtt_stamp(69.375),'00:01:09.375')

    def test_escape_and_roundtrip(self):
        text='</script><script>throw Error(1)</script> & "@@DATA@@" @@MOVIE@@'
        self.doc.deck['cards'][0]['title']=text
        self.meta['captions'][0]['text']=text
        self.video.write_bytes(bytes(range(256))*4001+b'X')
        data=web30.lesson_data(self.doc.deck,self.meta)
        web30.write_player(self.target,self.video,data,text,self.event)
        html=self.target.read_text(encoding='utf8')
        self.assertNotIn('<script>throw Error',html)
        payload=re.search(r'id="lesson" type="application/json">([^<]+)</script>',html).group(1)
        self.assertEqual(json.loads(payload),data)
        self.assertIn('&lt;script&gt;',data['vtt'])
        movie=re.search(r'id="movie">([^<]+)</script>',html).group(1)
        self.assertEqual(base64.b64decode(movie,validate=True),self.video.read_bytes())
        self.assertNotIn(str(self.tmp),html)

    def test_cancel_preserves_previous_work(self):
        def render(job,out,notify,cancel,lesson):
            out.write_bytes(b'temporary clip')
            self.event.set()
        with patch.object(studio20,'create',side_effect=render):
            with self.assertRaises(runner12.Cancelled):
                web30.create(self.doc.job,self.target,print,self.event,self.doc.deck)
        self.assertFalse(list(self.tmp.iterdir()))
        self.event.clear()
        self.target.write_text('original')
        with self.assertRaises(FileExistsError):
            web30.create(self.doc.job,self.target,print,self.event,self.doc.deck)
        self.assertEqual(self.target.read_text(),'original')

    def test_refuse_wrong_extension(self):
        with self.assertRaises(ValueError):
            web30.create(self.doc.job,self.video,print,self.event,self.doc.deck)
        self.assertFalse(self.video.exists())

if __name__=='__main__':unittest.main()
