"""Subset exchange regression tests; no user data or network."""
import json
import os
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from app import core, editor, exchange, profiles, sheets, consumer
import test_core


class ExchangeTests(unittest.TestCase):
    setUp=test_core.RoundTrip.setUp
    tearDown=test_core.RoundTrip.tearDown
    key='pronom.format.fmt/354'
    extra='pronom.format.fmt/477'
    meta='noark.5.meta.M300'

    def session(self,name='data',store=None):
        folder=self.root/name;core.save(folder/'catalog.json',self.catalog);core.save(folder/'assessments.json',self.store if store is None else store)
        return editor.Session(folder)

    def add(self,s,ref=None,**kwargs):
        opts=dict(texts={'nb-NO':('Faglig tekst æøå\n=tekst','Tiltak'),'nn-NO':('Fagleg tekst','')});opts.update(kwargs)
        return s.edit(ref or self.key,**opts)[0]

    def approve(self,s,ident,lang='nb-NO'):
        a=editor.record(s.store,ident);s.approve([(ident,lang,a['revision'],a['translations'][lang]['revision'])])

    def rows(self,s,**opts):
        kw=dict(mode='professional');kw.update(opts);return exchange.export_rows(s.catalog,s.store,**kw)

    def plan(self,s,rows,m): return exchange.preview(s.catalog,s.store,rows,m)

    def test_export_filters_shared_targets_and_languages(self):
        s=self.session(); ident=self.add(s,targets=[self.extra]); self.add(s,self.meta); self.approve(s,ident)
        rows,m=self.rows(s,dataset='pronom',references=[self.key,self.extra],languages=['NO-BM'],status='approved')
        self.assertEqual(len(rows),1);self.assertEqual(rows[0][7],ident)
        self.assertEqual(len(self.rows(s,references=[self.extra],languages=['NO-NN'])[0]),1)
        self.assertEqual(len(self.rows(s,dataset='metadata')[0]),2)
        self.assertEqual(set(json.loads(m['assessment_baselines'])),{ident})
        with self.assertRaises(ValueError): self.rows(s,references=[])
        with self.assertRaises(ValueError): self.rows(s,dataset='pronom',status='missing')
        rows,_=self.rows(s,dataset='pronom',mode='existing');self.assertEqual(len(rows),4) # x-fmt/354 has two empty rows
        rows,_=self.rows(s,dataset='pronom',mode='empty');self.assertEqual(len(rows),6);self.assertFalse(any(r[7] for r in rows))

    def test_three_formats_peer_exchange_and_idempotency(self):
        src=self.session('src');ident=self.add(src,targets=[self.extra]);self.approve(src,ident);self.add(src,self.meta)
        rows,m=self.rows(src,dataset='pronom',languages=['NO-BM'],contributor='IKAR',source='Test contribution')
        for fmt in ('xlsx','ods','json'):
            with self.subTest(fmt=fmt):
                dst=self.session(fmt); self.add(dst,self.meta,texts={'nb-NO':('Unrelated','')});unrelated=deepcopy(dst.store['assessments'][0]);path=self.root/f'peer.{fmt}'
                exchange.write(path,src.catalog,rows,m,data=src.data);rr,mm=exchange.read(path);self.assertEqual((rr,mm),(rows,m))
                before=(dst.data/'assessments.json').read_bytes();plan=self.plan(dst,rr,mm);self.assertEqual(plan.counts()['new'],1);self.assertEqual((dst.data/'assessments.json').read_bytes(),before)
                self.assertEqual(plan.apply(dst),1);a=editor.record(dst.store,ident);self.assertEqual(set(a['translations']),{'nb-NO'});self.assertEqual(a['translations']['nb-NO']['review_status'],'draft');self.assertEqual(a['revision'],1);self.assertEqual(editor.record(dst.store,unrelated['id']),unrelated)
                self.assertEqual(self.plan(dst,rr,mm).counts()['unchanged'],1);self.assertEqual(self.plan(dst,rr,mm).apply(dst),0)
                receipt=core.read(next((dst.data/'history').glob('exchange-*.json')));self.assertEqual(receipt['contributor'],'IKAR');self.assertEqual(receipt['after_digest'],core.digest(dst.store));self.assertEqual(receipt['changes'][0]['local_id'],ident)
                self.assertFalse(consumer.build_bundle(dst.catalog,dst.store)['common']['assessments'])

    def test_unrelated_updates_do_not_block_subset(self):
        s=self.session();ident=self.add(s);other=self.add(s,self.meta);self.approve(s,ident,'nn-NO');nn=deepcopy(editor.record(s.store,ident)['translations']['nn-NO'])
        rows,m=self.rows(s,dataset='pronom',languages=['nb-NO']); rows[0][14]='Ny vurdering'
        s.edit(self.meta,ident=other,texts={'nb-NO':('Other edit','')}); unrelated=deepcopy(editor.record(s.store,other))
        plan=self.plan(s,rows,m);self.assertEqual(plan.counts()['updated'],1);plan.apply(s)
        a=editor.record(s.store,ident);self.assertEqual(a['translations']['nb-NO']['comment'],'Ny vurdering');self.assertEqual(a['translations']['nn-NO'],nn);self.assertEqual(editor.record(s.store,other),unrelated)

    def test_conflict_requires_explicit_selection_and_keeps_other_language(self):
        src=self.session('src');ident=self.add(src);dst=self.session('dst',src.store);self.approve(dst,ident,'nn-NO');prior=deepcopy(editor.record(dst.store,ident)['translations']['nn-NO'])
        src.edit(self.key,ident=ident,texts={'nb-NO':('Ny kilde','')});rows,m=self.rows(src,languages=['nb-NO']);plan=self.plan(dst,rows,m);item=plan.items[0]
        self.assertEqual(item.status,'conflict');self.assertTrue(item.selectable);self.assertEqual(plan.apply(dst),0)
        with self.assertRaises(ValueError):plan.apply(dst,[item.key])
        self.assertEqual(plan.apply(dst,[item.key],accept_conflicts=[item.key]),1);self.assertEqual(editor.record(dst.store,ident)['translations']['nn-NO'],prior);self.assertEqual(editor.record(dst.store,ident)['translations']['nb-NO']['comment'],'Ny kilde')
        self.assertEqual(self.plan(dst,rows,m).counts()['unchanged'],1)

    def test_selective_import_and_stale_preview(self):
        src=self.session('src');one=self.add(src);two=self.add(src,self.meta);rows,m=self.rows(src)
        dst=self.session('dst');plan=self.plan(dst,rows,m);self.assertEqual(plan.counts()['new'],2)
        self.assertEqual(plan.apply(dst,[one]),1);self.assertIsNotNone(editor.record(dst.store,one));self.assertIsNone(editor.record(dst.store,two))
        with self.assertRaises(ValueError):plan.apply(dst,[two])
        new=self.plan(dst,rows,m);self.assertEqual(new.apply(dst,[two]),1)
        rows,m=self.rows(src);src.edit(self.key,ident=one,texts={'nb-NO':('Changed','')});rows,m=self.rows(src);p=self.plan(dst,rows,m)
        external=editor.Session(dst.data);self.add(external,self.extra);before=(dst.data/'assessments.json').read_bytes()
        with self.assertRaises(ValueError):p.apply(dst,[one],accept_conflicts=[one])
        self.assertEqual((dst.data/'assessments.json').read_bytes(),before)

    def test_blank_cells_no_delete_and_retired_not_resurrected(self):
        s=self.session();ident=self.add(s);old=deepcopy(s.store);rows,m=self.rows(s,languages=['nb-NO']);rows[0][14]=rows[0][15]='';self.assertEqual(self.plan(s,rows,m).apply(s),0);self.assertEqual(s.store,old)
        rows,m=self.rows(s,languages=['nb-NO']);rows[0][18]='retire';p=self.plan(s,rows,m);self.assertEqual(p.counts()['retired'],1);p.apply(s);self.assertEqual(editor.record(s.store,ident)['review_status'],'retired')
        rows,m=exchange.export_rows(s.catalog,old,mode='professional');p=self.plan(s,rows,m);self.assertEqual(p.items[0].status,'conflict');self.assertFalse(p.items[0].selectable)

    def test_new_rows_and_legacy_workbook(self):
        s=self.session();rows,m=exchange.export_rows(s.catalog,s.store,dataset='pronom',mode='empty',references=[self.key]);rows[0][14]='Bokmål';rows[1][14]='Nynorsk'
        p=self.plan(s,rows,m);self.assertEqual(p.counts()['new'],1);p.apply(s);self.assertEqual(set(s.store['assessments'][0]['translations']),{'nb-NO','nn-NO'})
        self.assertEqual(self.plan(s,rows,m).counts()['unchanged'],1)
        old_rows=core.rows_for(s.catalog,s.store,'metadata','empty',language=['nb-NO']);old_m=profiles.bind_manifest(core.make_manifest(s.catalog,s.store,old_rows),profiles.COMMON,s.store)
        old_rows[0][14]='Legacy contribution';p=self.plan(s,old_rows,old_m);p.apply(s);self.assertEqual(len(s.store['assessments']),2)
        with self.assertRaises(ValueError):self.plan(s,old_rows,old_m)

    def test_invalid_input_and_overwrite_protection(self):
        s=self.session();self.add(s);rows,m=self.rows(s);before=(s.data/'assessments.json').read_bytes()
        for field,value in [(1,'Tampered'),(8,'99'),(9,'selected'),(19,'unknown'),(17,'suppress')]:
            rr=deepcopy(rows);rr[0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.plan(s,rr,m)
        with self.assertRaises(ValueError):self.plan(s,rows,dict(m,profile='profile.depot.ikar'))
        with self.assertRaises(ValueError):self.plan(s,rows,dict(m,catalog_revision='different'))
        self.assertEqual((s.data/'assessments.json').read_bytes(),before)
        for target in (s.data/'assessments.json',s.data/'catalog.json',s.data/'history'/'foo.json'):
            with self.assertRaises(ValueError):exchange.write(target,s.catalog,rows,m,data=s.data,overwrite=True)
        with self.assertRaises(ValueError):exchange.read(s.data/'assessments.json')
        bundle=self.root/'knowledge.json';core.save(bundle,consumer.build_bundle(s.catalog,s.store))
        with self.assertRaises(ValueError):exchange.read(bundle)
        with self.assertRaises(ValueError):exchange.write(bundle,s.catalog,rows,m,data=s.data,overwrite=True)
        path=self.root/'exchange.json';exchange.write(path,s.catalog,rows,m)
        with self.assertRaises(ValueError):exchange.write(path,s.catalog,rows,m)
        exchange.write(path,s.catalog,rows,m,overwrite=True);self.assertEqual(exchange.read(path),(rows,m))

    def test_shared_change_invalidates_all_active_languages(self):
        s=self.session();ident=self.add(s,self.meta);self.approve(s,ident,'nb-NO');self.approve(s,ident,'nn-NO')
        rows,m=self.rows(s,languages=['nb-NO']);rows[0][9]='selected';rows[0][12]='Ja'
        p=self.plan(s,rows,m);p.apply(s);a=editor.record(s.store,ident);self.assertEqual(a['applicable_versions'],['noark.5.5.0']);self.assertEqual({t['review_status'] for t in a['translations'].values()},{'draft'})

    def test_cli_json_and_select(self):
        src=self.session('src');ident=self.add(src);dst=self.session('dst');path=self.root/'exchange.json'
        def run(s,*args,ok=True):
            p=subprocess.run([sys.executable,'-m','app','--data',str(s.data),*args],capture_output=True,text=True);self.assertEqual(p.returncode==0,ok,p.stderr);return p
        run(src,'export',str(path),'--mode','professional');run(dst,'import',str(path));self.assertEqual(editor.Session(dst.data).store,self.store)
        run(dst,'import',str(path),'--apply','--select',ident);self.assertEqual(len(editor.Session(dst.data).store['assessments']),1)
        run(src,'export',str(path),'--mode','professional',ok=False);run(src,'export',str(path),'--mode','professional','--overwrite')


class QtExchangeSmoke(unittest.TestCase):
    def test_dialogs(self):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try: from PySide6.QtWidgets import QApplication
        except ImportError: self.skipTest('Optional PySide6 not installed')
        from app.gui import Window
        from app.exchange_gui import ExportDialog, ImportDialog
        app=QApplication.instance() or QApplication([])
        fixture=ExchangeTests();fixture.setUp();self.addCleanup(fixture.tearDown);src=fixture.session('src');ident=fixture.add(src);dst=fixture.session('dst')
        w=Window(src.data);self.addCleanup(w.close);self.assertTrue(w.export_button.isEnabled());self.assertTrue(w.import_button.isEnabled())
        dlg=ExportDialog(w,src,[fixture.key],[fixture.key],'nb-NO','all','pronom');self.addCleanup(dlg.close);rows,m=dlg.payload();self.assertEqual(len(rows),2)
        p=fixture.plan(dst,rows,m);dlg2=ImportDialog(w,dst,p,fixture.root/'peer.json');self.addCleanup(dlg2.close);self.assertEqual([i.key for i in dlg2.selection()],[ident]);dlg2.mark_regular(False);self.assertFalse(dlg2.apply_button.isEnabled());dlg2.mark_regular(True);self.assertTrue(dlg2.apply_button.isEnabled())
