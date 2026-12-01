"""Reference catalogue and spreadsheet round-trip, independent of DWM."""
import hashlib
import json
import re
import subprocess
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter

VERSIONS = ('3.1', '4.0', '5.0')
VERSION_IDS = tuple('noark.5.'+v for v in VERSIONS)

def version_id(v):
    return v if v.startswith('noark.5.') else 'noark.5.'+v
FIELDS = ('reference', 'name', 'version', 'category', 'mime', 'source', 'available_versions', 'assessment_id', 'revision', 'scope', '3.1', '4.0', '5.0', 'language', 'comment', 'recommended_action', 'related_references', 'merge_mode', 'action', 'additional_targets')
EDIT = FIELDS[9:]
ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    temp.replace(path)

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def git_revision(root):
    try:
        return subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None

def text(value):
    if value is None: return ''
    if isinstance(value,(list,dict)): return json.dumps(value,ensure_ascii=False,sort_keys=True)
    return str(value)

def build_catalog(pronom, dwm, reference_root, pronom_origin='https://github.com/nationalarchives/pronom'):
    pronom, dwm, reference_root = Path(pronom), Path(dwm), Path(reference_root)
    if not (pronom/'signatures').is_dir(): raise ValueError('Missing PRONOM signatures directory')
    refs = {}; sources = {}; p_rev=git_revision(pronom); d_rev=git_revision(dwm); n_rev=git_revision(reference_root)
    def load_raw(root, path, origin, rev):
        raw=(root/path).read_bytes(); key=origin+'/'+Path(path).as_posix()
        sources[key]={'sha256':hashlib.sha256(raw).hexdigest(),'git_revision':rev}
        return raw, origin+'/blob/'+(rev or 'HEAD')+'/'+Path(path).as_posix()
    def load(root, path, origin, rev):
        raw, url=load_raw(root,path,origin,rev)
        return json.loads(raw.decode('utf-8-sig')), url
    def add(key, kind, name, source, version='', category='', mime='', versions=(), definition='', details=None):
        item=refs.setdefault(key,{'reference':key,'dataset':kind,'name':text(name),'version':text(version),'category':text(category),'mime':text(mime),'sources':[],'available_versions':[],'definitions':{}})
        if source not in item['sources']: item['sources'].append(source)
        versions=tuple(version_id(v) for v in versions)
        item['available_versions']=sorted(set(item['available_versions'])|set(versions))
        for v in versions or ('general',):
            record={'name':text(name),'description':text(definition),'details':details or {}}
            if v in item['definitions'] and item['definitions'][v]!=record: raise ValueError(f'Conflicting reference {key} {v}')
            item['definitions'][v]=record
    paths=sorted(p.relative_to(pronom) for p in (pronom/'signatures').glob('*/*.json') if p.parent.name in ('fmt','x-fmt'))
    if not paths: raise ValueError('No PRONOM format files found')
    for path in paths:
        r,s=load(pronom,path,pronom_origin,p_rev)
        puid=f'{path.parent.name}/{path.stem}'
        if not re.fullmatch(r'(?:x-)?fmt/\d+',puid): raise ValueError(puid)
        ids=r.get('identifiers') or []
        declared=[i['identifierText'] for i in ids if i.get('identifierType')=='PUID']
        if declared and puid not in declared: raise ValueError(f'PUID mismatch: {path}')
        add('pronom.format.'+puid,'pronom',r['formatName'],s,r.get('version'),r.get('formatTypes'),', '.join(i['identifierText'] for i in ids if i.get('identifierType')=='MIME'),definition=r.get('formatDescription'))
    base=Path('config/noark5'); origin='https://github.com/IKAMR/data-workflow-manager'
    def d(path): return load(dwm,base/path,origin,d_rev)
    for v in VERSIONS:
        r,s=d(Path('standards/metadata')/(v+'.json'))
        for m in r['metadata']:
            add('noark.5.meta.'+m['metadata_id'],'metadata',m['name'],s,versions=(v,),definition=m.get('normative_properties',{}).get('definition'),details={'registry_status':r.get('status'),'source_location':m.get('source_location'),'normative_properties':m.get('normative_properties',{})})
        r,s=d(Path('standards/requirements')/(v+'.json'))
        for m in r['requirements']:
            add('noark.5.'+v+'.requirement.'+m['requirement_id'],'requirements',m.get('subject',m['requirement_id']),s,versions=(v,),definition=m.get('normative_summary'),details={'registry_status':r.get('status'),'source_location':m.get('source_location'),'id_role':m.get('id_role')})
    ns={'xs':'http://www.w3.org/2001/XMLSchema'}
    for v in VERSIONS:
        path=Path('docs/kilder/noark/noark5')/('v'+v)/'schemas/metadatakatalog.xsd'
        raw,s=load_raw(reference_root,path,'https://github.com/IKAMR/digital-archive-workflow',n_rev)
        root=ET.fromstring(raw); found=set()
        for element in root:
            name=element.get('name')
            if not name: continue
            ids=[(doc.text or '').strip() for doc in element.findall('xs:annotation/xs:documentation',ns)]
            for mid in (i for i in ids if re.fullmatch(r'M\d{3}',i)):
                if mid in found: raise ValueError(f'Duplicate XSD metadata {v}: {mid}')
                found.add(mid); key='noark.5.meta.'+mid
                restrictions=[{'base':e.get('base'),'facets':[{'type':f.tag.split('}')[-1],'value':f.get('value')} for f in e if f.get('value') is not None]} for e in element.findall('.//xs:restriction',ns)]
                extra={'xsd_name':name,'xsd_type':element.tag.split('}')[-1],'restrictions':restrictions}
                if key in refs and version_id(v) in refs[key]['definitions']:
                    item=refs[key]; item['definitions'][version_id(v)]['details']['xsd']=extra
                    if s not in item['sources']: item['sources'].append(s)
                else:
                    add(key,'metadata',name,s,versions=(v,),details={'xsd':extra,'registry_status':'xsd_identifier_only'})
        if not found: raise ValueError(f'No metadata IDs in XSD {v}')
    def add_values(key, label, source, version, details, values):
        add(key,'valuesets',label,source,versions=(version,),details=details)
        for value in values:
            literal=text(value); vid=hashlib.sha256(literal.encode('utf-8')).hexdigest()[:24]
            add(key+'.value.'+vid,'values',literal,source,versions=(version,),details={'value':value,'value_set':key})
    r,s=d(Path('standards/noark5_standard_values.json'))
    for v, info in r['versions'].items():
        for key,m in info.get('value_sets',{}).items():
            add_values('noark.5.valueset.'+key,key,s,v,m,m.get('values',[]))
    r,s=d(Path('standards/noark5_semantic_values_v021_a6.json'))
    for v, info in r.get('xsd_enumerations_by_version',{}).items():
        for key,values in info.items():
            add_values('noark.5.xsd_valueset.'+key,key,s,v,{'values':values,'source_status':r.get('status')},values)
    for m in r.get('concepts',[]):
        add('noark.5.concept.'+m['concept_id'],'concepts',m['preferred_label'],s,versions=tuple(m.get('exact_xsd_literals',{})),details=m)
    r,s=d(Path('tests/xpath_catalog_2026_05_26.json'))
    for m in r['tests']:
        ident=m['test_id']; key='test.'+ident if ident.startswith(('kdrs.','dwm.')) else 'test.dwm.'+ident
        add(key,'tests',m.get('name',ident),s,versions=m.get('noark_versions') or (),details={'legacy':m.get('legacy'),'version_basis':m.get('version_basis')})
    r,s=d(Path('external/arkade5_test_catalog.json'))
    for m in r['tests']:
        add('test.arkade5.'+m['arkade_test_id'],'tests',m['name_nb'],s,definition=m.get('logic_summary_nb'),details={'source_provenance':m.get('source_provenance')})
    r,s=d(Path('control-profile-dwm-draft-v1.json'))
    for m in r['requirements']:
        add('test.dwm.control.'+m['control_id'],'tests',m['control_id'],s,details={'control_profile':r.get('profile_id'),'approved':r.get('approved'),'control':m})
    r,s=load(dwm,Path('config/operations.json'),origin,d_rev)
    for key,m in r['operations'].items():
        add('workflow.dwm.'+key,'workflow',m.get('short_name',key),s,details=m)
    r,s=d(Path('standards/delivery_value_conditions_v023_a10.json'))
    for v,info in r['versions'].items():
        for m in info.get('rules',[]):
            add_values('noark.5.delivery_valueset.'+m['metadata_id'],m['xml_field'],s,v,m,m.get('delivery_values',[]))
    r,s=load(dwm,Path('config/formats/nasjonalarkivet_2026-11-10.json'),origin,d_rev)
    add('policy.'+r['policy_id'],'policies',r['title'],s,definition=r.get('notes'))
    for m in r['accepted_puids']:
        key='pronom.format.'+m['puid']
        if key in refs: refs[key].setdefault('policy_references',[]).append('policy.'+r['policy_id'])
    for status in ('unknown','ambiguous','identified','error'):
        add('identification.status.'+status,'identification',status,'urn:dakm:internal-status:v1')
    for k in ('period','access_test','additional_observed_values','period_source_divergence','document_activity_without_folder_or_journal','arkade5_external_errors','arkade5_fills_dwm_gaps'):
        add('assessment.topic.'+k,'review',k,'urn:dakm:internal-topic:v1')
    result={'schema_version':1,'references':sorted(refs.values(),key=lambda x:x['reference']),'sources':sources,'source_revisions':{'pronom':p_rev,'dwm':d_rev,'noark_reference':n_rev}}
    result['revision']=digest(result)
    return result

def empty_assessments(): return {'schema_version':1,'revision':0,'assessments':[]}

def ref_map(catalog): return {r['reference']:r for r in catalog['references']}

def reference_prefix(r):
    return [r['reference'],r['name'],r['version'],r['category'],r['mime'],'; '.join(r['sources']),'; '.join(r['available_versions'])]

def reference_rows(catalog, rows):
    keys={r[0] for r in rows}
    result=[['Reference','Noark version','Reference name','Reference description','Reference details','Source']]
    for r in catalog['references']:
        if r['reference'] not in keys: continue
        for v,defn in sorted(r['definitions'].items()):
            desc=defn['description']; detail=text(defn['details']); source='; '.join(r['sources'])
            for offset in range(0,max(len(desc),len(detail),1),16000):
                result.append([r['reference'],v,defn['name'],desc[offset:offset+16000],detail[offset:offset+16000],source])
    return result

# Schema 2: shared applicability, language-specific texts and revisions.
from . import legacy
from .languages import normalize, DEFAULTS
from copy import deepcopy

def empty_assessments(): return {'schema_version':2,'revision':0,'assessments':[]}

def migrate(store):
    if store['schema_version']==2: return deepcopy(store)
    if store['schema_version']!=1: raise ValueError('Unsupported assessment schema')
    result=deepcopy(store); result['schema_version']=2
    for a in result['assessments']:
        lang=normalize(a.pop('language')); a['translations']={lang:{'comment':a.pop('comment'),'recommended_action':a.pop('recommended_action'),'revision':a['revision'],'review_status':a['review_status']}}
    return result

def rows_for(catalog,store,dataset='all',mode='empty',selected=(),language=DEFAULTS):
    store=migrate(store); langs=tuple(dict.fromkeys(normalize(x) for x in ([language] if isinstance(language,str) else language)))
    refs=ref_map(catalog); selected=set(selected)
    if selected-set(refs): raise ValueError('Unknown selected reference')
    eligible={k for k,r in refs.items() if (dataset=='all' or r['dataset']==dataset) and (not selected or k in selected)}
    rows=[]; covered=set()
    if mode=='existing':
        for a in store['assessments']:
            targets={a['reference'],*a['additional_targets']}
            if not targets&eligible or a['review_status']=='retired': continue
            covered.update(targets)
            for lang in langs:
                t=a['translations'].get(lang,{})
                rows.append(reference_prefix(refs[a['reference']])+[a['id'],str(a['revision']),a['scope'],*['Ja' if version_id(v) in a['applicable_versions'] else '' for v in VERSIONS],lang,t.get('comment',''),t.get('recommended_action',''),'; '.join(a['related_references']),a['merge_mode'],'','; '.join(a['additional_targets'])])
    for key in sorted(eligible-covered):
        for lang in langs: rows.append(reference_prefix(refs[key])+['','','all','','','',lang,'','','','append','',''])
    return sorted(rows,key=lambda r:(r[0],r[7],r[13]))

def make_manifest(catalog,store,rows):
    m=legacy.make_manifest(catalog,store,rows);m['schema_version']='2';m['languages']=json.dumps(sorted({r[13] for r in rows}));return m

def apply_import(catalog,store,manifest,rows):
    store=migrate(store)
    if manifest.get('schema_version')!='2': raise ValueError('Export a new a2 workbook before importing')
    if manifest.get('store_revision')!=str(store['revision']): raise ValueError('Stale workbook: export again')
    if manifest.get('catalog_revision')!=catalog['revision']: raise ValueError('Reference catalogue revision mismatch')
    allowed=set(json.loads(manifest['exported_refs'])); refs=ref_map(catalog)
    official={k:reference_prefix(r) for k,r in refs.items()}
    if not allowed<=set(official) or manifest.get('reference_digest')!=digest(sorted(official[k] for k in allowed)): raise ValueError('Invalid manifest references')
    langs=set(json.loads(manifest['languages'])); current={a['id']:a for a in store['assessments']}; groups={}; seen=set(); counts=Counter(); pending=[]
    shared=('reference','scope','applicable_versions','related_references','merge_mode','additional_targets')
    for n,row in enumerate(rows,2):
        if not any(row): continue
        if len(row)!=len(FIELDS): raise ValueError('Wrong column count')
        r=dict(zip(FIELDS,row)); key=r['reference']; lang=normalize(r['language']); ident=r['assessment_id']; old=current.get(ident)
        if lang not in langs: raise ValueError('Language not selected for export')
        if key not in allowed or row[:7]!=official[key]: raise ValueError('Invalid or edited reference')
        if ident and (not old or old['reference']!=key or old['review_status']=='retired' or str(old['revision'])!=r['revision']): raise ValueError('Revision/reference mismatch')
        if not ident and r['revision']: raise ValueError('Invalid new record')
        if r['action'] not in ('','retire'): raise ValueError('Invalid action')
        if r['action']=='retire' and not old: raise ValueError('Cannot retire new assessment')
        t=(old or {}).get('translations',{}).get(lang,{})
        if not any((r['comment'].strip(),r['recommended_action'].strip(),r['action'])) and not t and r['merge_mode'] not in ('inherit','suppress'): counts['empty']+=1;continue
        if old and (ident,lang) in seen: raise ValueError('Duplicate assessment/language')
        if old: seen.add((ident,lang))
        # Reuse a1 validation for each row, independent of translation state.
        flat=dict(old or {},language=lang,comment=t.get('comment',''),recommended_action=t.get('recommended_action','')) if old else None
        if flat: flat.pop('translations',None)
        tmp={'schema_version':1,'revision':store['revision'],'assessments':[flat] if flat else []}
        m=dict(manifest,schema_version='1'); rr=list(row);rr[13]=lang
        if old and not r['action'] and r['merge_mode'] not in ('inherit','suppress') and not (rr[14] or rr[15]): rr[14]=t.get('comment','');rr[15]=t.get('recommended_action','')
        _,c,p=legacy.apply_import(catalog,tmp,m,[rr]); validated=p[0] if p else flat
        if not validated: counts['empty']+=1;continue
        payload={k:validated[k] for k in shared}; group=ident or digest(payload)
        if group not in groups: groups[group]=(old,payload,{},False)
        base,prior,translations,retire=groups[group]
        if prior!=payload: raise ValueError('Conflicting shared applicability across translations')
        if lang in translations: raise ValueError('Duplicate new assessment/language; import separately for distinct comments with identical scope')
        translations[lang]=(validated['comment'],validated['recommended_action'])
        groups[group]=(base,prior,translations,retire or r['action']=='retire')
    for old,payload,translations,retire in groups.values():
        a=deepcopy(old) if old else dict(payload,id='assessment.'+payload['reference']+'.'+uuid.uuid4().hex,revision=0,review_status='draft',translations={})
        changed=not old or any(a[k]!=v for k,v in payload.items())
        if changed and old:
            for t in a['translations'].values(): t['review_status']='draft';t['revision']+=1
        a.update(payload)
        for lang,(comment,action) in translations.items():
            t=a['translations'].get(lang,{})
            if not t or (comment,action)!=(t['comment'],t['recommended_action']):
                a['translations'][lang]={'comment':comment,'recommended_action':action,'revision':t.get('revision',0)+1,'review_status':'draft'};changed=True
        if retire: a['review_status']='retired';changed=True
        elif changed: a['review_status']='draft'
        if changed:
            a['revision']+=1;pending.append(a);counts['retired' if retire else 'updated' if old else 'new']+=1
        else: counts['unchanged']+=1
    for a in pending: current[a['id']]=a
    return dict(store,schema_version=2,revision=store['revision']+bool(pending),assessments=sorted(current.values(),key=lambda a:a['id'])),dict(counts),pending
