import tempfile
import unittest
from pathlib import Path
from app import core
from app.browser import Browser

class BrowserTests(unittest.TestCase):
    def setUp(self):
        self.keys=['pronom.format.fmt/354','pronom.format.x-fmt/354','noark.5.meta.M300']
        self.cat={'revision':'fixture','references':[dict(reference=k,dataset='pronom' if i<2 else 'metadata',name=['PDF/A','Other','dokumentmedium'][i],version='',category='',mime='',sources=[],available_versions=[] if i<2 else list(core.VERSION_IDS),definitions={}) for i,k in enumerate(self.keys)]}
        self.store=core.empty_assessments(); self.store['assessments']=[dict(id='shared',reference=self.keys[0],additional_targets=[self.keys[1]],related_references=[],scope='all',applicable_versions=[],revision=1,review_status='draft',merge_mode='append',translations={'nb-NO':dict(comment='Faglig tekst',recommended_action='Kontroller',review_status='draft',revision=1)})]
        self.browser=Browser(self.cat,self.store)
    def test_all_and_datasets(self):
        self.assertEqual(len(self.browser.select()),3)
        self.assertEqual(len(self.browser.select(dataset='pronom')),2)
        self.assertEqual(len(self.browser.select(version='noark.5.5.0')),1)
    def test_shared_and_language(self):
        self.assertEqual(self.browser.assessment_count,1)
        self.assertEqual(len(self.browser.select(status='registered')),2)
        self.assertEqual(len(self.browser.select(status='draft')),2)
        self.assertEqual(len(self.browser.select(status='missing',language='NO-NN')),3)
        self.assertEqual(len(self.browser.select(status='approved')),0)
    def test_search(self):
        self.assertEqual(len(self.browser.select(query='PDF/A')),1)
        self.assertEqual(len(self.browser.select(query='faglig KONTROLLER')),2)
        self.assertEqual(len(self.browser.select(query='faglig',language='NO-NN')),0)
        self.assertEqual(len(self.browser.select(query='M300')),1)
    def test_readonly(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); core.save(p/'catalog.json',self.cat); core.save(p/'assessments.json',self.store)
            before={f.name:f.read_bytes() for f in p.iterdir()}
            Browser.load(p).select(status='draft')
            self.assertEqual(before,{f.name:f.read_bytes() for f in p.iterdir()})
    def test_invalid(self):
        with self.assertRaisesRegex(ValueError,'init-catalog'): Browser({'revision':None,'references':[]},self.store)
        self.store['profile']='profile.depot.ikamr'
        with self.assertRaisesRegex(ValueError,'profile.common'): Browser(self.cat,self.store)
    def test_retired(self):
        self.store['assessments'][0]['review_status']='retired'; browser=Browser(self.cat,self.store)
        self.assertEqual(len(browser.select(status='registered')),0)
        self.assertEqual(len(browser.select(status='retired')),2)

class QtSmoke(unittest.TestCase):
    def test_window(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        try: from PySide6.QtWidgets import QApplication
        except ImportError: self.skipTest('Optional PySide6 not installed')
        from app.gui import Window
        fixture=BrowserTests(); fixture.setUp()
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); core.save(p/'catalog.json',fixture.cat); core.save(p/'assessments.json',fixture.store)
            w=Window(p); w.show(); app.processEvents()
            self.assertEqual(w.proxy.rowCount(),3)
            w.status.setCurrentIndex(w.status.findData('draft')); self.assertEqual(w.proxy.rowCount(),2)
            self.assertIn('Faglig tekst',w.professional.toPlainText())
            w.language.setCurrentIndex(w.language.findData('nn-NO')); self.assertEqual(w.proxy.rowCount(),0)
            w.close()
