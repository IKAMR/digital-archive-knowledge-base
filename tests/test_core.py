import tempfile
import unittest
from pathlib import Path
from app import core, sheets

class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.p=self.root/'pronom'; self.d=self.root/'dwm';self.n=self.root/'reference'
        def j(root,path,data): core.save(root/path,data)
        for puid,name in [('fmt/354','PDF/A'),('fmt/477','PDF/A'),('x-fmt/354','Another format')]:
            j(self.p,'signatures/'+puid+'.json',{'formatName':name,'version':'1b','identifiers':[{'identifierType':'PUID','identifierText':puid},{'identifierType':'MIME','identifierText':'application/pdf'}],'formatDescription':'Source text'})
        base='config/noark5/'
        for v in core.VERSIONS:
            j(self.d,base+'standards/metadata/'+v+'.json',{'status':'partial','metadata':[{'metadata_id':'M300','name':'dokumentmedium','normative_properties':{'definition':'Definition'}}]})
            j(self.d,base+'standards/requirements/'+v+'.json',{'status':'partial','requirements':[]})
            p=self.n/f'docs/kilder/noark/noark5/v{v}/schemas/metadatakatalog.xsd';p.parent.mkdir(parents=True);p.write_text('<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:simpleType name="dokumentmedium"><xs:annotation><xs:documentation>M300</xs:documentation></xs:annotation><xs:restriction base="xs:string"><xs:minLength value="1"/></xs:restriction></xs:simpleType><xs:simpleType name="tittel"><xs:annotation><xs:documentation>M020</xs:documentation></xs:annotation></xs:simpleType></xs:schema>')
        j(self.d,base+'standards/noark5_standard_values.json',{'versions':{'3.1':{'value_sets':{'M300_dokumentmedium':{'values':['Elektronisk arkiv']}}}}})
        j(self.d,base+'standards/noark5_semantic_values_v021_a6.json',{'xsd_enumerations_by_version':{'3.1':{'M300':['Elektronisk arkiv']}},'concepts':[]})
        j(self.d,base+'tests/xpath_catalog_2026_05_26.json',{'tests':[{'test_id':'kdrs.c01','name':'Arkiv','noark_versions':list(core.VERSIONS)}]})
        j(self.d,base+'external/arkade5_test_catalog.json',{'tests':[{'arkade_test_id':'N5.47','name_nb':'Systemidentifikasjoner'}]})
        j(self.d,base+'control-profile-dwm-draft-v1.json',{'requirements':[{'control_id':'xpath'}]})
        j(self.d,base+'standards/delivery_value_conditions_v023_a10.json',{'versions':{'3.1':{'rules':[]}}})
        j(self.d,'config/operations.json',{'operations':{'metadata_inventory':{'short_name':'Metadata'}}})
        j(self.d,'config/formats/nasjonalarkivet_2026-11-10.json',{'policy_id':'test_policy','title':'Test policy','accepted_puids':[]})
        self.catalog=core.build_catalog(self.p,self.d,self.n); self.store=core.empty_assessments()
    def tearDown(self): self.tmp.cleanup()
    def export(self,dataset='metadata',mode='empty',store=None):
        store=store or self.store; rows=core.rows_for(self.catalog,store,dataset,mode,language='nb-NO');return rows,core.make_manifest(self.catalog,store,rows)
    def edit(self,row,**kwargs):
        for k,v in kwargs.items():row[core.FIELDS.index(k)]=v
    def test_catalogue(self):
        r=core.ref_map(self.catalog);self.assertIn('pronom.format.x-fmt/354',r);self.assertIn('pronom.format.fmt/354',r);self.assertIn('noark.5.meta.M020',r);self.assertEqual(r['noark.5.meta.M300']['available_versions'],list(core.VERSION_IDS));self.assertIn('xsd',r['noark.5.meta.M300']['definitions']['noark.5.5.0']['details']);self.assertEqual(len(self.store['assessments']),0)
    def test_blank_both(self):
        rows,m=self.export()
        for ext in ('xlsx','ods'):
            path=self.root/('test.'+ext);sheets.write(path,rows,m,core.reference_rows(self.catalog,rows)); rr,mm=sheets.read(path);self.assertEqual(rows,rr);self.assertEqual(m,mm);s,c,p=core.apply_import(self.catalog,self.store,mm,rr);self.assertEqual(s,self.store);self.assertEqual(c['empty'],len(rows))
    def test_cross_format(self):
        rows,m=self.export();r=rows[-1];self.edit(r,scope='selected',comment='Æ Ø Å\n=not a formula',recommended_action='Undersøk');self.edit(r,**{'3.1':'Ja','4.0':'X'})
        for ext in ('xlsx','ods'):
            path=self.root/('edited.'+ext);sheets.write(path,rows,m); rr,mm=sheets.read(path);self.assertEqual(rr,rows);new,c,p=core.apply_import(self.catalog,self.store,mm,rr);self.assertEqual(c['new'],1);self.assertEqual(p[0]['applicable_versions'],['noark.5.3.1','noark.5.4.0']);self.assertEqual(p[0]['translations']['nb-NO']['comment'],'Æ Ø Å\n=not a formula');self.assertEqual(p[0]['review_status'],'draft');er,em=self.export(mode='existing',store=new);out=self.root/('roundtrip.'+('ods' if ext=='xlsx' else 'xlsx'));sheets.write(out,er,em);readr,readm=sheets.read(out);res,cc,_=core.apply_import(self.catalog,new,readm,readr);self.assertEqual(res,new);self.assertEqual(cc['unchanged'],1)
    def test_stale_and_tamper(self):
        rows,m=self.export();self.edit(rows[0],comment='Test');new,_,_=core.apply_import(self.catalog,self.store,m,rows)
        with self.assertRaisesRegex(ValueError,'Stale'):core.apply_import(self.catalog,new,m,rows)
        rows[0][1]='Changed official reference'
        with self.assertRaisesRegex(ValueError,'edited reference'):core.apply_import(self.catalog,self.store,m,rows)
    def test_shared_targets(self):
        rows,m=self.export('pronom');self.edit(rows[0],comment='Shared',additional_targets='pronom.format.fmt/477');new,c,p=core.apply_import(self.catalog,self.store,m,rows);self.assertEqual(c['new'],1);rr=core.rows_for(self.catalog,new,'pronom','existing',['pronom.format.fmt/477'],language='nb-NO');self.assertEqual(len(rr),1);self.assertEqual(rr[0][7],p[0]['id'])
    def test_invalid_scope(self):
        rows,m=self.export();self.edit(rows[0],scope='selected',comment='test')
        with self.assertRaisesRegex(ValueError,'applicability'):core.apply_import(self.catalog,self.store,m,rows)
    def test_preserve_and_retire(self):
        rows,m=self.export();self.edit(rows[0],comment='test',recommended_action='Action');new,_,_=core.apply_import(self.catalog,self.store,m,rows);r,m=self.export(mode='existing',store=new);self.edit(r[0],comment='',recommended_action='New action');update,c,_=core.apply_import(self.catalog,new,m,r);self.assertEqual(c['updated'],1);self.assertEqual(update['assessments'][0]['translations']['nb-NO']['comment'],'test');r,m=self.export(mode='existing',store=update);self.edit(r[0],action='retire');ret,c,_=core.apply_import(self.catalog,update,m,r);self.assertEqual(c['retired'],1);self.assertEqual(ret['assessments'][0]['review_status'],'retired')

if __name__=='__main__': unittest.main()

class Multilingual(unittest.TestCase):
    setUp=RoundTrip.setUp
    tearDown=RoundTrip.tearDown
    edit=RoundTrip.edit
    def test_shared_translation(self):
        rows=core.rows_for(self.catalog,self.store,'metadata',selected=['noark.5.meta.M300']); m=core.make_manifest(self.catalog,self.store,rows)
        self.assertEqual([r[13] for r in rows],['nb-NO','nn-NO'])
        self.edit(rows[0],comment='Bokmål');self.edit(rows[1],comment='Nynorsk')
        for ext in ('xlsx','ods'):
            path=self.root/f'multi.{ext}';sheets.write(path,rows,m); rr,mm=sheets.read(path);new,c,p=core.apply_import(self.catalog,self.store,mm,rr)
            self.assertEqual(c['new'],1);self.assertEqual(set(p[0]['translations']),{'nb-NO','nn-NO'})
            a=new['assessments'][0];a['translations']['nb-NO']['review_status']='approved'
            er=core.rows_for(self.catalog,new,'metadata','existing',language='NO-NN');em=core.make_manifest(self.catalog,new,er)
            r=next(r for r in er if r[7]);self.edit(r,comment='Ny nynorsk')
            result,_,_=core.apply_import(self.catalog,new,em,er);t=result['assessments'][0]['translations'];self.assertEqual(t['nb-NO']['review_status'],'approved');self.assertEqual(t['nb-NO']['revision'],1);self.assertEqual(t['nn-NO']['revision'],2)
    def test_migrate(self):
        old={'schema_version':1,'revision':4,'assessments':[{'id':'x','language':'nb','comment':'Tekst','recommended_action':'','revision':3,'review_status':'approved'}]}
        new=core.migrate(old);self.assertEqual(new['assessments'][0]['translations']['nb-NO']['comment'],'Tekst');self.assertEqual(old['schema_version'],1)
    def test_fallback(self):
        from app.languages import lookup
        a={'translations':{'nb-NO':{'review_status':'approved','comment':'tekst'}}}
        self.assertIsNone(lookup(a,'NO-NN'));self.assertTrue(lookup(a,'NO-NN',['NO-BM'])['fallback'])
