import unittest
from app import core, profiles, sheets
import test_core

class DepotProfiles(unittest.TestCase):
    setUp=test_core.RoundTrip.setUp
    tearDown=test_core.RoundTrip.tearDown
    edit=test_core.RoundTrip.edit
    def set(self,store,mode='append',comment='Text',lang='nb-NO',scope='all',selected=False):
        rows=core.rows_for(self.catalog,store,'metadata',selected=['noark.5.meta.M300'],language=lang)
        self.edit(rows[0],merge_mode=mode,comment=comment,scope=scope)
        if selected:self.edit(rows[0],**{'5.0':'Ja'})
        m=core.make_manifest(self.catalog,store,rows)
        result,_,_=core.apply_import(self.catalog,store,m,rows)
        return result
    def approve(self,store):
        for a in store['assessments']:
            for t in a['translations'].values():t['review_status']='approved'
        return store
    def test_isolation(self):
        root=self.root/'local';profiles.create(root,'alpha','Alpha');profiles.create(root,'beta','Beta')
        pa,a=profiles.load(root,'alpha');pb,b=profiles.load(root,'beta')
        updated=self.set(a);profiles.save(pa,updated,'alpha')
        self.assertEqual(profiles.load(root,'beta')[1],b)
        self.assertEqual(self.store['assessments'],[])
        self.assertEqual(profiles.load(root,'alpha')[1],updated)
        with self.assertRaises(ValueError):profiles.create(root,'../outside','Invalid')
        with self.assertRaises(ValueError):profiles.create(root,'alpha','Duplicate')
    def test_modes(self):
        key='noark.5.meta.M300';common=self.approve(self.set(self.store,comment='Common'))
        for mode in ('append','replace','inherit','suppress'):
            with self.subTest(mode=mode):
                own=self.set(self.store,mode,comment='' if mode in ('inherit','suppress') else 'Own',scope='selected',selected=True)
                self.assertEqual(len(own['assessments']),1)
                # Drafts never change approved advice unless explicitly previewed.
                self.assertEqual(len(profiles.effective(common,own,key,'nb-NO','5.0')['entries']),1)
                self.approve(own)
                result=profiles.effective(common,own,key,'nb-NO','5.0')
                expected={'append':['Common','Own'],'replace':['Own'],'inherit':['Common'],'suppress':[]}[mode]
                self.assertEqual([x['translation']['comment'] for x in result['entries']],expected)
                self.assertEqual([x['translation']['comment'] for x in profiles.effective(common,own,key,'nb-NO','4.0')['entries']],['Common'])
                self.assertEqual(len(profiles.effective(common,own,key,'nn-NO','5.0')['entries']),0)
    def test_workbooks(self):
        common=self.approve(self.set(self.store,comment='Felles tekst'));root=self.root/'depots';profiles.create(root,'alpha','Alpha');_,own=profiles.load(root,'alpha')
        rows=core.rows_for(self.catalog,own,'metadata',language='NO-NN')
        manifest=profiles.bind_manifest(core.make_manifest(self.catalog,own,rows),'alpha',own,common)
        for ext in ('xlsx','ods'):
            p=self.root/f'profile.{ext}';sheets.write(p,rows,manifest,inherited=profiles.inherited_rows(common,rows))
            rr,mm=sheets.read(p);profiles.check_manifest(mm,'alpha',own,common)
            with self.assertRaisesRegex(ValueError,'profile mismatch'):profiles.check_manifest(mm,'beta',own,common)
            with self.assertRaisesRegex(ValueError,'Common knowledge changed'):profiles.check_manifest(mm,'alpha',own,self.store)
            self.edit(rr[0],comment='Nynorsk tekst');updated,_,_=core.apply_import(self.catalog,own,mm,rr)
            with self.assertRaisesRegex(ValueError,'Stale'):profiles.check_manifest(mm,'alpha',updated,common)
            self.assertEqual(updated['profile'],'profile.depot.alpha')
    def test_suppression_roundtrip(self):
        own=self.set(self.store,'suppress','');rows=core.rows_for(self.catalog,own,'metadata','existing',language='nb-NO');m=core.make_manifest(self.catalog,own,rows)
        result,counts,_=core.apply_import(self.catalog,own,m,rows);self.assertEqual(result,own);self.assertEqual(counts['unchanged'],1)
    def test_cli(self):
        import subprocess,sys
        data=self.root/'data';core.save(data/'catalog.json',self.catalog);core.save(data/'assessments.json',self.store)
        root=self.root/'depots';base=[sys.executable,'-m','app','--data',str(data),'--depot-root',str(root)]
        def run(*args,ok=True):
            p=subprocess.run(base+list(args),capture_output=True,text=True);self.assertEqual(p.returncode==0,ok,p.stderr);return p
        run('create-profile','alpha','--name','Alpha');run('create-profile','beta','--name','Beta')
        path=self.root/'a.ods';run('--profile','alpha','export',str(path),'--dataset','metadata','--mode','effective')
        rows,m=sheets.read(path);self.edit(rows[0],comment='Local');sheets.write(path,rows,m)
        run('--profile','beta','import',str(path),'--apply',ok=False);run('import',str(path),'--apply',ok=False)
        run('--profile','alpha','import',str(path),'--apply');self.assertEqual(core.read(data/'assessments.json'),self.store)
        self.assertEqual(len(profiles.load(root,'alpha')[1]['assessments']),1);self.assertEqual(len(profiles.load(root,'beta')[1]['assessments']),0)
