import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from copy import deepcopy
from app import core, profiles, consumer, review, sheets
from dakm_consumer import KnowledgeBase
import test_core

class ConsumerTests(unittest.TestCase):
    setUp=test_core.RoundTrip.setUp
    tearDown=test_core.RoundTrip.tearDown
    edit=test_core.RoundTrip.edit

    def make(self,store=None,key='pronom.format.fmt/354',mode='append',comment='Fagleg vurdering',language='NO-NN',version=None,related='',targets=''):
        store=store if store is not None else self.store
        rows=core.rows_for(self.catalog,store,selected=[key],language=language)
        self.edit(rows[0],comment=comment,merge_mode=mode,related_references=related,additional_targets=targets)
        if version: self.edit(rows[0],scope='selected',**{version:'Ja'})
        updated,_,_=core.apply_import(self.catalog,store,core.make_manifest(self.catalog,store,rows),rows)
        return updated

    def approved(self,store,language='NO-NN',profile='common'):
        a=store['assessments'][-1]; from app.languages import normalize
        return review.approve(self.catalog,store,profile,a['id'],language,a['revision'],a['translations'][normalize(language)]['revision'])[0]

    def test_empty_and_aliases(self):
        kb=KnowledgeBase(consumer.build_bundle(self.catalog,self.store))
        self.assertEqual(kb.lookup('fmt/354')['reference'],'pronom.format.fmt/354')
        self.assertTrue(kb.lookup('x-fmt/354')['found'])
        self.assertTrue(kb.lookup('UNKNOWN')['found'])
        self.assertTrue(kb.lookup('kdrs.c01')['found'])
        self.assertTrue(kb.lookup('arkade5.N5.47')['found'])
        self.assertFalse(kb.lookup('fmt/999999')['found'])
        self.assertEqual(kb.lookup('M300',version='5.0')['definition']['details']['xsd']['xsd_name'],'dokumentmedium')
        self.assertIsNotNone(kb.lookup('fmt/354',version='5.0')['definition'])
        self.assertEqual(len(kb.lookup_many(['M300','UNKNOWN'])),2)
        with self.assertRaises(ValueError): kb.lookup('M300',version='999')

    def test_approved_language_only_and_revision(self):
        rows=core.rows_for(self.catalog,self.store,selected=['pronom.format.fmt/354'])
        self.edit(rows[0],comment='Bokmål',related_references='pronom.format.fmt/477')
        self.edit(rows[1],comment='Nynorsk',related_references='pronom.format.fmt/477')
        store,_,_=core.apply_import(self.catalog,self.store,core.make_manifest(self.catalog,self.store,rows),rows)
        a=store['assessments'][0]; self.assertEqual(KnowledgeBase(consumer.build_bundle(self.catalog,store)).lookup('fmt/354')['entries'],[])
        new,changed=review.approve(self.catalog,store,'common',a['id'],'NO-NN',1,1); self.assertTrue(changed)
        self.assertEqual(new['assessments'][0]['translations']['nb-NO']['review_status'],'draft')
        self.assertEqual(new['assessments'][0]['translations']['nb-NO']['revision'],1)
        with self.assertRaisesRegex(ValueError,'Stale'): review.approve(self.catalog,new,'common',a['id'],'NO-BM',1,1)
        bundle=consumer.build_bundle(self.catalog,new); self.assertNotIn('Bokmål',json.dumps(bundle,ensure_ascii=False))
        kb=KnowledgeBase(bundle); self.assertEqual(kb.lookup('fmt/354')['entries'],[])
        e=kb.lookup('fmt/354',fallback=['NO-NN'])['entries'][0]
        self.assertTrue(e['fallback']); self.assertEqual(e['language'],'nn-NO');self.assertEqual(e['related_references'],['pronom.format.fmt/477'])
        self.assertEqual(e['assessment_revision'],2)

    def test_private_inheritance_and_version(self):
        common=self.approved(self.make(key='noark.5.meta.M300',comment='Felles'))
        private=dict(self.store,profile='profile.depot.alpha')
        private=self.approved(self.make(private,key='noark.5.meta.M300',mode='replace',comment='Depot alpha',version='5.0'),profile='alpha')
        kb=KnowledgeBase(consumer.build_bundle(self.catalog,common,private,'alpha'))
        self.assertEqual([e['translation']['comment'] for e in kb.lookup('M300','NO-NN','5.0')['entries']],['Depot alpha'])
        self.assertEqual([e['translation']['comment'] for e in kb.lookup('M300','NO-NN','4.0')['entries']],['Felles'])
        self.assertEqual([e['translation']['comment'] for e in kb.lookup('M300','NO-NN')['entries']],['Felles'])
        public=consumer.build_bundle(self.catalog,common)
        self.assertNotIn('Depot alpha',json.dumps(public)); self.assertIsNone(public['depot'])
        with self.assertRaises(ValueError): consumer.build_bundle(self.catalog,common,private,'beta')
        with self.assertRaises(ValueError): consumer.build_bundle(self.catalog,common,private,'common')

    def test_unknown_reference_and_shared_targets(self):
        store=self.approved(self.make(key='identification.status.unknown',comment='Ukjent',related='pronom.format.fmt/354'))
        kb=KnowledgeBase(consumer.build_bundle(self.catalog,store)); e=kb.lookup('UNKNOWN','NO-NN')['entries'][0]
        self.assertEqual(e['related_references'],['pronom.format.fmt/354']); self.assertEqual(kb.lookup('fmt/354','NO-NN')['entries'],[])
        store=self.approved(self.make(targets='pronom.format.fmt/477'))
        kb=KnowledgeBase(consumer.build_bundle(self.catalog,store)); self.assertEqual(len(kb.lookup('fmt/477','NO-NN')['entries']),1)

    def test_integrity_and_bad_references(self):
        bundle=consumer.build_bundle(self.catalog,self.store); bundle['catalog']['references'][0]['name']='Changed'
        with self.assertRaisesRegex(ValueError,'Bundle digest'): KnowledgeBase(bundle)
        cat=deepcopy(self.catalog); cat['references'].append(deepcopy(cat['references'][0])); cat['revision']=core.digest({k:v for k,v in cat.items() if k!='revision'})
        with self.assertRaisesRegex(ValueError,'Duplicate'): consumer.catalogue_report(cat)
        store=self.make();store['assessments'][0]['related_references']=['missing']
        with self.assertRaisesRegex(ValueError,'Unknown'): consumer.build_bundle(self.catalog,store)
        bundle=consumer.build_bundle(self.catalog,self.store); bundle['coverage']['counts']={};bundle['bundle_revision']=core.digest({k:v for k,v in bundle.items() if k!='bundle_revision'})
        with self.assertRaisesRegex(ValueError,'coverage'): KnowledgeBase(bundle)
        with self.assertRaisesRegex(ValueError,'Baseline'): consumer.catalogue_report(self.catalog,True)

    def test_standalone_stdlib(self):
        # A DWM-like directory with its own app package, no DAKM app or dependencies.
        root=self.root/'consumer_only';root.mkdir();shutil.copytree(Path(__file__).resolve().parents[1]/'dakm_consumer',root/'dakm_consumer');(root/'app').mkdir()
        (root/'app'/'__init__.py').write_text('raise RuntimeError("consumer must not import app")')
        core.save(root/'bundle.json',consumer.build_bundle(self.catalog,self.store))
        env=dict(os.environ);env.pop('PYTHONPATH',None)
        p=subprocess.run([sys.executable,'-S','-c','from dakm_consumer import KnowledgeBase; assert KnowledgeBase.load("bundle.json").lookup("fmt/354")["found"]'],cwd=root,env=env,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)

    def test_cli_bundle_approval_and_source_check(self):
        root=self.root/'data';core.save(root/'catalog.json',self.catalog);store=self.make();core.save(root/'assessments.json',store)
        depots=self.root/'private';base=[sys.executable,'-m','app','--data',str(root),'--depot-root',str(depots)]
        def run(*args,ok=True):
            p=subprocess.run(base+list(args),capture_output=True,text=True);self.assertEqual(p.returncode==0,ok,p.stderr);return p
        report=json.loads(run('verify-catalog','--pronom',str(self.p),'--dwm',str(self.d),'--reference-root',str(self.n)).stdout);self.assertTrue(report['source_rebuild_verified'])
        run('verify-catalog','--strict',ok=False)
        a=store['assessments'][0];run('approve',a['id'],'--language','NO-NN','--assessment-revision','1','--translation-revision','1')
        self.assertTrue((root/'history'/'revision-00000001.json').exists())
        run('approve',a['id'],'--language','NO-NN','--assessment-revision','1','--translation-revision','1',ok=False)
        file=self.root/'knowledge.json';run('build-bundle',str(file));result=json.loads(run('bundle-lookup',str(file),'fmt/354','--language','NO-NN').stdout);self.assertEqual(len(result['entries']),1)
        run('build-bundle',str(root/'catalog.json'),ok=False)
        run('create-profile','alpha','--name','Alpha');run('--profile','alpha','build-bundle',str(self.root/'private.json'),ok=False)
        run('--profile','alpha','build-bundle',str(self.root/'private.json'),'--allow-private')
        self.assertEqual(KnowledgeBase.load(self.root/'private.json').profile,'profile.depot.alpha')
        p=self.p/'signatures/fmt/354.json';value=core.read(p);value['formatName']='Changed';core.save(p,value)
        run('verify-catalog','--pronom',str(self.p),'--dwm',str(self.d),'--reference-root',str(self.n),ok=False)

    def test_production_sized_synthetic_catalogue(self):
        cat=deepcopy(self.catalog)
        sample=core.ref_map(cat)['pronom.format.fmt/354']
        for i in range(1,2572):
            if i in (354,477): continue
            r=deepcopy(sample);r['reference']='pronom.format.fmt/'+str(i);cat['references'].append(r)
        cat['revision']=core.digest({k:v for k,v in cat.items() if k!='revision'})
        kb=KnowledgeBase(consumer.build_bundle(cat,self.store));self.assertGreaterEqual(len(kb.refs),2571)
        self.assertEqual(len(kb.lookup_many(['fmt/'+str(i) for i in range(1,2572)])),2571)
        # Multilingual template manifest spans multiple cells; preserve all selected keys.
        rows=core.rows_for(cat,self.store,'pronom'); m=core.make_manifest(cat,self.store,rows)
        self.assertGreater(len(m['exported_refs']),32767)
        for ext in ('xlsx','ods'):
            with self.subTest(ext=ext):
                path=self.root/f'large.{ext}';sheets.write(path,rows,m);rr,mm=sheets.read(path)
                self.assertEqual((rr,mm),(rows,m))
                new,counts,_=core.apply_import(cat,self.store,mm,rr);self.assertEqual(new,self.store);self.assertEqual(counts['empty'],len(rows))
