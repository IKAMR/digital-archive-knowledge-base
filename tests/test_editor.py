import unittest
from copy import deepcopy
from pathlib import Path
from app import core, editor, review, consumer
from app.browser import Browser, approval_candidates
import test_core


class EditorTests(unittest.TestCase):
    setUp = test_core.RoundTrip.setUp
    tearDown = test_core.RoundTrip.tearDown
    key='pronom.format.fmt/354'
    extra='pronom.format.fmt/477'
    meta='noark.5.meta.M300'

    def session(self):
        folder=self.root/'data'; core.save(folder/'catalog.json',self.catalog); core.save(folder/'assessments.json',self.store)
        return editor.Session(folder)

    def create(self,s,reference=None,**kwargs):
        args=dict(texts={'NO-BM':('Bokmål','Tiltak'),'NO-NN':('Nynorsk','Tiltak')}); args.update(kwargs)
        ident,changed=s.edit(reference or self.key,**args); self.assertTrue(changed); return ident

    def request(self,s,ident,lang='nb-NO'):
        a=editor.record(s.store,ident); return (ident,lang,a['revision'],a['translations'][lang]['revision'])

    def test_create_save_reload_and_history(self):
        s=self.session(); before=(s.data/'catalog.json').read_bytes(); ident=self.create(s,targets=[self.extra],related=[self.meta]); a=editor.record(s.store,ident)
        self.assertEqual(a['revision'],1);self.assertEqual(s.store['revision'],1);self.assertEqual(set(a['translations']),{'nb-NO','nn-NO'})
        self.assertEqual((s.data/'catalog.json').read_bytes(),before);self.assertEqual(editor.Session(s.data).store,s.store)
        self.assertTrue((s.data/'history/revision-00000000.json').exists())
        self.assertEqual(len(Browser(s.catalog,s.store).select(status='draft')),2)
        # No change should not write or increment.
        self.assertFalse(s.edit(self.key,ident=ident,targets=[self.extra],related=[self.meta],texts={'nb-NO':('Bokmål','Tiltak')})[1]);self.assertEqual(s.store['revision'],1)
        s.edit(self.key,ident=ident,texts={'nb-NO':('Ny','Tiltak')})
        self.assertEqual(editor.record(s.store,ident)['additional_targets'],[self.extra]);self.assertEqual(editor.record(s.store,ident)['related_references'],[self.meta])
        self.assertEqual([a['revision'] for _,_,a in s.history(ident)],[2,1]);self.assertEqual(len(s.store['assessments']),1)

    def test_language_independence_and_bundle(self):
        s=self.session(); ident=self.create(s); self.assertEqual(s.approve([self.request(s,ident)]),1)
        old=deepcopy(editor.record(s.store,ident)['translations']['nb-NO'])
        s.edit(self.key,ident=ident,texts={'nn-NO':('Ny nynorsk','')}); a=editor.record(s.store,ident)
        self.assertEqual(a['translations']['nb-NO'],old);self.assertEqual(a['translations']['nn-NO']['revision'],2);self.assertEqual(a['translations']['nn-NO']['review_status'],'draft')
        kb=consumer.KnowledgeBase(consumer.build_bundle(s.catalog,s.store));self.assertEqual(len(kb.lookup('fmt/354','NO-BM')['entries']),1);self.assertEqual(kb.lookup('fmt/354','NO-NN')['entries'],[])
        s.edit(self.key,ident=ident,texts={'nb-NO':('Ny bokmål','')});self.assertEqual(editor.record(s.store,ident)['translations']['nb-NO']['review_status'],'draft')

    def test_add_missing_language_without_new_assessment(self):
        s=self.session(); ident=self.create(s,texts={'nb-NO':('Bokmål',''),'nn-NO':('','')});self.assertEqual(len(editor.record(s.store,ident)['translations']),1)
        s.approve([self.request(s,ident)]);old=deepcopy(editor.record(s.store,ident)['translations']['nb-NO'])
        s.edit(self.key,ident=ident,texts={'nn-NO':('Nynorsk','')});a=editor.record(s.store,ident);self.assertEqual(len(s.store['assessments']),1);self.assertEqual(a['translations']['nb-NO'],old);self.assertEqual(a['translations']['nn-NO']['revision'],1)

    def test_shared_scope_invalidates_both_once(self):
        s=self.session(); ident=self.create(s,self.meta);self.assertEqual(s.approve([self.request(s,ident),self.request(s,ident,'nn-NO')]),2)
        s.edit(self.meta,ident=ident,scope='selected',versions=['noark.5.5.0'],texts={'nb-NO':('Ny','')});a=editor.record(s.store,ident)
        self.assertEqual(a['revision'],3);self.assertEqual(s.store['revision'],3);self.assertEqual(a['applicable_versions'],['noark.5.5.0']);self.assertEqual({t['review_status'] for t in a['translations'].values()},{'draft'});self.assertEqual({t['revision'] for t in a['translations'].values()},{3})
        s.approve([self.request(s,ident)]);kb=consumer.KnowledgeBase(consumer.build_bundle(s.catalog,s.store));self.assertEqual(kb.lookup('M300',version='4.0')['entries'],[]);self.assertEqual(len(kb.lookup('M300',version='5.0')['entries']),1)

    def test_invalid_edits_leave_store_untouched(self):
        s=self.session(); ident=self.create(s); before=(s.data/'assessments.json').read_bytes();history=list((s.data/'history').iterdir())
        for kw in [dict(targets=['bad']),dict(targets=[self.meta]),dict(related=['bad']),dict(scope='selected',versions=['noark.5.5.0']),dict(targets=[self.extra,self.extra]),dict(texts={'nb-NO':('','')}),dict(ident='bad')]:
            args=dict(ident=ident,texts={'nb-NO':('Changed','')});args.update(kw)
            with self.subTest(kw=kw),self.assertRaises(ValueError):s.edit(self.key,**args)
        self.assertEqual((s.data/'assessments.json').read_bytes(),before);self.assertEqual(list((s.data/'history').iterdir()),history)
        with self.assertRaises(ValueError):s.edit(self.key,texts={'nb-NO':('','')})
        with self.assertRaisesRegex(ValueError,'identisk'):s.edit(self.key,texts={'nb-NO':('Bokmål','Tiltak'),'nn-NO':('Nynorsk','Tiltak')})

    def test_stale_after_external_edit_or_catalogue_change(self):
        s=self.session(); other=editor.Session(s.data); ident=self.create(s)
        with self.assertRaisesRegex(ValueError,'endret på disk'):other.edit(self.key,texts={'nb-NO':('Lost update','')})
        old=editor.Session(s.data);cat=core.read(s.data/'catalog.json');cat['revision']='new';core.save(s.data/'catalog.json',cat)
        with self.assertRaisesRegex(ValueError,'endret på disk'):old.approve([self.request(old,ident)])
        self.assertEqual(core.read(s.data/'assessments.json'),s.store)

    def test_batch_atomic_and_deduplicated_identity(self):
        s=self.session(); first=self.create(s,targets=[self.extra]); second=self.create(s,self.meta)
        req1=self.request(s,first);req2=self.request(s,second);before=deepcopy(s.store)
        self.assertEqual(len(approval_candidates(Browser(s.catalog,s.store).select(),'nb-NO')),2)
        self.assertFalse(approval_candidates(Browser(s.catalog,s.store).select(),'nb-NO','approved'))
        with self.assertRaisesRegex(ValueError,'Stale'):s.approve([req1,(*req2[:3],99)])
        with self.assertRaisesRegex(ValueError,'Duplicate'):s.approve([req1,req1])
        self.assertEqual(s.store,before);self.assertEqual(core.read(s.data/'assessments.json'),before)
        self.assertEqual(s.approve([req1,req2]),2);self.assertEqual(s.store['revision'],3)
        self.assertEqual(s.approve([self.request(s,first)]),0);self.assertEqual(s.store['revision'],3)
        self.assertEqual(len(Browser(s.catalog,s.store).select(status='approved')),3)
        self.assertEqual(len(Browser(s.catalog,s.store).select(status='draft',language='NO-NN')),3)

    def test_retired_not_resurrected(self):
        s=self.session(); ident=self.create(s);st=deepcopy(s.store);a=editor.record(st,ident);a['translations']['nn-NO']['review_status']='retired';core.save(s.data/'assessments.json',st);s=editor.Session(s.data)
        s.edit(self.key,ident=ident,targets=[self.extra],texts={'nb-NO':('Updated','')});a=editor.record(s.store,ident);self.assertEqual(a['translations']['nn-NO']['review_status'],'retired');self.assertEqual(a['translations']['nn-NO']['revision'],1)
        with self.assertRaises(ValueError):s.edit(self.key,ident=ident,targets=[self.extra],texts={'nn-NO':('Changed','')})
        with self.assertRaises(ValueError):s.approve([self.request(s,ident,'nn-NO')])

    def test_preserve_existing_spreadsheet_round_trip_and_unrelated(self):
        s=self.session(); first=self.create(s); second=self.create(s,self.meta); old=deepcopy(editor.record(s.store,second))
        rows=core.rows_for(s.catalog,s.store,'pronom','existing',selected=[self.key]); manifest=core.make_manifest(s.catalog,s.store,rows)
        s.edit(self.key,ident=first,texts={'nb-NO':('Edited','')});self.assertEqual(editor.record(s.store,second),old)
        with self.assertRaisesRegex(ValueError,'Stale'):core.apply_import(s.catalog,s.store,manifest,rows)
        rows=core.rows_for(s.catalog,s.store,'pronom','existing',selected=[self.key]);manifest=core.make_manifest(s.catalog,s.store,rows)
        result,_,pending=core.apply_import(s.catalog,s.store,manifest,rows);self.assertFalse(pending);self.assertEqual(result,s.store)

    def test_common_only(self):
        s=self.session();store=dict(s.store,profile='profile.depot.ikamr');core.save(s.data/'assessments.json',store)
        with self.assertRaisesRegex(ValueError,'profile mismatch'):editor.Session(s.data)


class QtEditorSmoke(unittest.TestCase):
    def test_editor_window(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try: from PySide6.QtWidgets import QApplication
        except ImportError: self.skipTest('Optional PySide6 not installed')
        from app.gui import Window, EditDialog, approvals, ApprovalDialog, HistoryDialog
        fixture=EditorTests();fixture.setUp();self.addCleanup(fixture.tearDown);s=fixture.session()
        app=QApplication.instance() or QApplication([])
        w=Window(s.data);w.show();app.processEvents();self.addCleanup(w.close)
        w.dataset.setCurrentIndex(w.dataset.findData('pronom'));w.query.setText('fmt/354');w.update_table()
        self.assertTrue(w.new_button.isEnabled());self.assertFalse(w.edit_button.isEnabled())
        dialog=EditDialog(w,w.session,fixture.key,None,'nb-NO');dialog.fields['nb-NO'][0].setPlainText('Faglig tekst');dialog.fields['nn-NO'][0].setPlainText('Fagleg tekst');dialog.targets.setText(fixture.extra);dialog.save()
        self.assertIsNotNone(dialog.saved_id);w._refresh_session_view(fixture.key,dialog.saved_id);self.assertTrue(w.edit_button.isEnabled());self.assertIn('Faglig tekst',w.professional.toPlainText())
        w.query.clear();w.update_table();items=approvals(w.model.entries,'nb-NO');self.assertEqual(len(items),1)
        a,t=items[0];preview=ApprovalDialog(w,items,'nb-NO');preview.close();w.session.approve([(a['id'],'nb-NO',a['revision'],t['revision'])]);w._refresh_session_view(fixture.key,dialog.saved_id)
        self.assertFalse(w.approve_button.isEnabled());w.language.setCurrentIndex(w.language.findData('nn-NO'));self.assertTrue(w.approve_button.isEnabled());self.assertIn('Fagleg tekst',w.professional.toPlainText())
        history=HistoryDialog(w,w.session.history(a['id']));self.assertGreaterEqual(history.choice.count(),2);history.close();w.close()
