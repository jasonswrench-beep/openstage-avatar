# SPDX-License-Identifier: Apache-2.0
import json,os,time,unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import drafts49 as drafts,review50,scripts48 as scripts,test_preview49 as prior

class CompareTests(unittest.TestCase):
    def test_line_changes(self):
        self.assertEqual(review50.differences('A\nB\nC','A\nNew\nC'),[(1,2,1,2)])
        self.assertEqual(review50.differences('A\nB','A\nB\nC'),[(2,2,2,3)])
        self.assertEqual(review50.differences('A',''),[(0,1,0,0)])
        self.assertEqual(review50.differences('A\nB','A\n\nB '),[])

@unittest.skipUnless(os.name=='nt','Windows script recovery')
class ReturnedScripts(unittest.TestCase):
    setUp=prior.Recovery.setUp
    start=prior.Recovery.start
    window=prior.Recovery.window
    cleanup_window=prior.Recovery.cleanup_window

    def deliver(self,edits,number=1):
        folder=self.root/f'avatar-50-{number}'
        draft,_=self.start()
        for index,value in edits.items():self.rows[index].text=value
        draft.flush(self.rows)
        draft.flush(self.rows,sent=folder)
        draft.close()
        updated=list(self.rows)
        for n,i in enumerate(sorted(edits),1):
            row=self.rows[i]
            future=drafts.script_key(row.identity,f'assets/video/{folder.name}{n:07}.{row.fmt}',row.text)
            updated[i]=replace(row,original=row.text,key=future,saved=False)
        for r in self.rows:r.text=r.original
        return updated

    def test_return_crash_and_compare(self):
        self.deliver({0:'First revision.',2:'Second revision.'})
        with patch.object(scripts.messagebox,'askyesnocancel',return_value=True):
            app=self.window()
            app.w.update()
        self.assertEqual(app.index,0)
        self.assertEqual(app.comparison.indices,[0,2])
        app.comparison.use_original()
        app.w.update()
        self.assertEqual(app.index,2)
        self.assertFalse(app.rows[0].changed)
        self.assertTrue(app.rows[2].changed)
        app.comparison.close()
        self.assertTrue(app.flush_draft())
        app.w.destroy()
        _,saved=self.start()
        self.assertEqual(saved,{self.rows[2].key:'Second revision.'})

    def test_saved_references_acknowledge_only_those_slides(self):
        previous=self.rows
        self.rows=self.deliver({0:'New intro.',1:'New summary.'})
        self.rows[0].saved=True
        draft,saved=self.start()
        self.assertFalse(saved)
        draft.flush(self.rows)
        draft.close()
        self.rows=previous
        _,saved=self.start()
        self.assertEqual(saved,{previous[1].key:'New summary.'})

    def test_latest_return_survives_multiple_unsaved_edits(self):
        initial=self.rows
        self.rows=self.deliver({1:'Take one.'})
        self.rows=self.deliver({1:'Take two.'},2)
        latest=self.rows
        self.rows=initial
        draft,saved=self.start()
        self.assertEqual(saved,{initial[1].key:'Take two.'})
        draft.close()
        self.rows=latest
        latest[1].saved=True
        draft,saved=self.start()
        self.assertFalse(saved)
        self.assertFalse(draft.path.exists())

    def test_acknowledgement_keeps_later_edit(self):
        self.rows=self.deliver({1:'Applied.'})
        draft,_=self.start()
        self.rows[1].text='Not sent yet.'
        draft.flush(self.rows)
        draft.close()
        self.rows[1].saved=True
        self.rows[1].text=self.rows[1].original
        draft,saved=self.start()
        self.assertEqual(saved,{self.rows[1].key:'Not sent yet.'})
        self.assertEqual(len(draft.saved),1)

    def test_per_entry_expiry(self):
        draft,_=self.start()
        self.rows[0].text='Old.'
        with patch.object(drafts.time,'time',return_value=time.time()-drafts.WEEK-1):
            draft.flush(self.rows)
        self.rows[1].text='Recent.'
        draft.flush(self.rows)
        draft.close()
        _,saved=self.start()
        self.assertEqual(saved,{self.rows[1].key:'Recent.'})

    def test_previous_preview_text_migrates(self):
        draft,_=self.start()
        draft.close()
        payload={self.rows[0].key:'Older recovery.'}
        draft.path.write_bytes(drafts.protect(json.dumps(payload).encode(),self.project))
        draft,saved=self.start()
        self.assertEqual(saved,payload)
        draft.flush([])
        self.assertFalse(draft.path.exists())
