"""Release, precise PUID search and approved-only bundle regression tests."""
import os
import subprocess
import sys
import unittest
from copy import deepcopy
from unittest.mock import patch
from app import bundles, consumer, core, editor
from app.browser import Browser, reference_sort_key
from app.version import VERSION, DISPLAY_VERSION
import test_core


class VersionTests(unittest.TestCase):
    def test_authoritative_release(self):
        self.assertEqual(core.read(core.ROOT/'manifest.json')['version'],VERSION)
        self.assertEqual(DISPLAY_VERSION,'v'+VERSION)
        project=(core.ROOT/'pyproject.toml').read_text(encoding='utf-8')
        self.assertIn('dynamic = ["version"]',project)
        self.assertIn('version = {attr = "app.version.VERSION"}',project)
        self.assertNotRegex(project,r'(?m)^version\s*=\s*"')
        proc=subprocess.run([sys.executable,'-m','app','--version'],cwd=core.ROOT,capture_output=True,text=True,check=True)
        self.assertEqual(proc.stdout.strip(),'DAKM '+DISPLAY_VERSION)
        self.assertIn('DAKM '+DISPLAY_VERSION,subprocess.check_output([sys.executable,'-m','app','--help'],cwd=core.ROOT,text=True))


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.keys=['fmt/1','fmt/2','fmt/10','fmt/115','x-fmt/1','x-fmt/25','x-fmt/100']
        refs=[dict(reference='pronom.format.'+k,dataset='pronom',name='Windows Bitmap' if k=='fmt/115' else 'Format '+k,version='',category='',mime='',sources=['source'],available_versions=[],definitions={'general':{'description':'Relates to x-fmt/25' if k=='fmt/115' else ''}}) for k in self.keys]
        refs.append(dict(reference='noark.5.meta.M300',dataset='metadata',name='dokumentmedium',version='',category='',mime='',sources=[],available_versions=list(core.VERSION_IDS),definitions={}))
        store=core.empty_assessments()
        store['assessments']=[dict(id='sample',reference='pronom.format.fmt/2',additional_targets=[],related_references=[],scope='all',applicable_versions=[],revision=1,review_status='draft',merge_mode='append',translations={'nb-NO':dict(comment='Faglig tekst om x-fmt/25',recommended_action='Kontroll',review_status='draft',revision=1)})]
        self.browser=Browser(dict(revision='fixture',references=refs),store)

    def results(self,**kwargs):
        return [r.reference['reference'].removeprefix('pronom.format.') for r in self.browser.select(**kwargs)]

    def test_namespaces_exact(self):
        for query in ('x-fmt','X-FMT/','pronom.format.x-fmt'):
            self.assertEqual(self.results(query=query,search_mode='reference'),self.keys[4:])
        self.assertEqual(self.results(query='fmt',search_mode='reference'),self.keys[:4])
        for key in ('fmt/1','x-fmt/1','fmt/115'):
            self.assertEqual(self.results(query=key,search_mode='reference'),[key])
        self.assertEqual(self.results(query='pronom.format.fmt/115',search_mode='reference'),['fmt/115'])
        self.assertEqual(self.results(query='Windows bitmap',search_mode='reference'),['fmt/115'])
        self.assertEqual(self.results(query='m300',search_mode='reference'),['noark.5.meta.M300'])
        self.assertEqual(self.results(query='fmt/999',search_mode='reference'),[])

    def test_fulltext_retains_cross_references(self):
        self.assertEqual(self.results(query='x-fmt/25',search_mode='fulltext'),['fmt/2','fmt/115','x-fmt/25'])
        self.assertEqual(self.results(query='x-fmt/25',search_mode='fulltext',language='NO-NN'),['fmt/115','x-fmt/25'])
        self.assertEqual(self.results(query='faglig',search_mode='reference'),[])
        self.assertEqual(self.results(query='faglig',search_mode='fulltext'),['fmt/2'])

    def test_combined_filters_and_sort(self):
        self.assertEqual(self.results(dataset='pronom',puid='fmt'),self.keys[:4])
        self.assertEqual(self.results(puid='x-fmt',query='x-fmt/25',search_mode='fulltext'),['x-fmt/25'])
        self.assertEqual(self.results(puid='fmt',status='draft'),['fmt/2'])
        self.assertEqual(self.results(puid='x-fmt',dataset='metadata'),[])
        self.assertEqual(self.results(puid='fmt',version='noark.5.5.0'),[])
        self.assertEqual(self.results(dataset='pronom'),self.keys)
        self.assertEqual(sorted(reversed(self.keys),key=reference_sort_key),self.keys)
        with self.assertRaises(ValueError): self.browser.select(puid='unknown')


def complete_catalogue(catalog):
    """Synthetic full baseline; not an official reference dataset."""
    cat=deepcopy(catalog); refs=core.ref_map(cat)
    def add(template,key):
        if key in refs: return
        item=deepcopy(refs[template]); item['reference']=key
        cat['references'].append(item); refs[key]=item
    for n in range(1,2571): add('pronom.format.fmt/354',f'pronom.format.fmt/{n}')
    for n in range(1,159): add('noark.5.meta.M300',f'noark.5.meta.M{n:03d}')
    # 158 general metadata IDs including M300; add one version-specific ID.
    add('noark.5.meta.M300','noark.5.meta.M999')
    last=refs['noark.5.meta.M999']; last['available_versions']=['noark.5.5.0']; last['definitions']={'noark.5.5.0':last['definitions']['noark.5.5.0']}
    for n in range(2,61): add('test.kdrs.c01',f'test.kdrs.c{n:02d}')
    for n in range(1,55): add('test.arkade5.N5.47',f'test.arkade5.N5.{n}')
    cat['source_revisions']={k:'a'*40 for k in ('pronom','dwm','noark_reference')}
    cat['revision']=core.digest({k:v for k,v in cat.items() if k!='revision'})
    return cat


class BundleTests(unittest.TestCase):
    setUp=test_core.RoundTrip.setUp
    tearDown=test_core.RoundTrip.tearDown

    def session(self,complete=True):
        data=self.root/'data'
        core.save(data/'catalog.json',complete_catalogue(self.catalog) if complete else self.catalog)
        core.save(data/'assessments.json',self.store)
        return editor.Session(data)

    def approved_session(self):
        s=self.session()
        ident,_=s.edit('pronom.format.fmt/354',targets=['pronom.format.fmt/477'],texts={'nb-NO':('Godkjent tekst','Tiltak'),'nn-NO':('Utkast som ikke skal med','')})
        a=editor.record(s.store,ident)
        s.approve([(ident,'nb-NO',a['revision'],a['translations']['nb-NO']['revision'])])
        s.edit('pronom.format.x-fmt/354',texts={'nb-NO':('Annet utkast','')})
        return s

    def test_strict_bundle_approved_only(self):
        s=self.approved_session(); before={f.name:f.read_bytes() for f in s.data.glob('*.json')}
        bundle=bundles.prepare_common(s); info=bundles.summary(bundle)
        self.assertEqual(bundle['producer_version'],VERSION)
        self.assertEqual(bundle['bundle_schema_version'],1)
        self.assertEqual(info['assessments'],1)
        self.assertEqual(info['translations'],{'nb-NO':1})
        self.assertFalse(bundle['coverage']['baseline_gaps'])
        self.assertFalse(bundle['coverage']['warnings'])
        path=self.root/'local'/'knowledge-common.json';bundles.write_common(s,path,bundle)
        kb=consumer.KnowledgeBase.load(path)
        self.assertEqual(len(kb.lookup('fmt/354')['entries']),1)
        self.assertEqual(len(kb.lookup('fmt/477')['entries']),1)
        self.assertFalse(kb.lookup('fmt/354',language='NO-NN')['entries'])
        self.assertFalse(kb.lookup('x-fmt/354')['entries'])
        self.assertIsNone(bundle['depot'])
        self.assertEqual(before,{f.name:f.read_bytes() for f in s.data.glob('*.json')})

    def test_protection_and_overwrite(self):
        s=self.session(); b=bundles.prepare_common(s); path=self.root/'bundle.json'
        bundles.write_common(s,path,b); before=path.read_bytes()
        for p in (path,s.data/'catalog.json',s.data/'assessments.json',self.root/'bundle.xlsx'):
            with self.assertRaises(ValueError): bundles.write_common(s,p,b)
        self.assertEqual(path.read_bytes(),before)
        bundles.write_common(s,path,b,overwrite=True);self.assertEqual(path.read_bytes(),before)
        other=self.root/'other.json';core.save(other,{'unrelated':'data'})
        with self.assertRaises(ValueError): bundles.write_common(s,other,b,overwrite=True)
        self.assertEqual(core.read(other),{'unrelated':'data'})
        self.assertEqual(bundles.summary(b)['assessments'],0)

    def test_stale_and_incomplete(self):
        s=self.session(); b=bundles.prepare_common(s); other=editor.Session(s.data)
        other.edit('pronom.format.fmt/354',texts={'nb-NO':('New','')})
        dest=self.root/'bundle.json'
        with self.assertRaisesRegex(ValueError,'endret på disk'): bundles.write_common(s,dest,b)
        self.assertFalse(dest.exists())
        incomplete=self.session(complete=False)
        with self.assertRaisesRegex(ValueError,'Baseline'): bundles.prepare_common(incomplete)

    def test_cli_bundle_version(self):
        s=self.session(complete=False); dest=self.root/'bundle.json'
        subprocess.run([sys.executable,'-m','app','--data',str(s.data),'build-bundle',str(dest)],check=True,capture_output=True,text=True)
        self.assertEqual(core.read(dest)['producer_version'],VERSION)


class QtA9Smoke(unittest.TestCase):
    def test_filters_and_bundle_dialog(self):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try: from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
        except ImportError: self.skipTest('Optional PySide6 not installed')
        from app.gui import Window
        fixture=BundleTests();fixture.setUp();self.addCleanup(fixture.tearDown)
        s=fixture.approved_session(); app=QApplication.instance() or QApplication([])
        w=Window(s.data);w.show();app.processEvents();self.addCleanup(w.close)
        self.assertTrue(w.windowTitle().endswith(DISPLAY_VERSION))
        w.query.setText('x-fmt');w.update_table();self.assertEqual(w.proxy.rowCount(),1)
        w.puid.setCurrentIndex(w.puid.findData('fmt'));self.assertEqual(w.proxy.rowCount(),0)
        dest=fixture.root/'gui-bundle.json'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(dest),'')), patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes), patch.object(QMessageBox,'information'):
            w.build_knowledge_bundle()
        self.assertEqual(consumer.KnowledgeBase.load(dest).profile,'profile.common')
        self.assertEqual(bundles.summary(core.read(dest))['assessments'],1)
