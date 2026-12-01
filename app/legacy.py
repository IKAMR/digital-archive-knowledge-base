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

def empty_assessments(): return {'schema_version':1,'revision':0,'assessments':[]}

def ref_map(catalog): return {r['reference']:r for r in catalog['references']}

def reference_prefix(r):
    return [r['reference'],r['name'],r['version'],r['category'],r['mime'],'; '.join(r['sources']),'; '.join(r['available_versions'])]

def rows_for(catalog, store, dataset='all', mode='empty', selected=(), language='nb'):
    refs=ref_map(catalog); selected=set(selected)
    if selected-set(refs): raise ValueError('Unknown selected reference')
    eligible={key for key,r in refs.items() if (dataset=='all' or r['dataset']==dataset) and (not selected or key in selected)}
    rows=[]; covered=set()
    if mode=='existing':
        for a in store['assessments']:
            targets={a['reference'],*a.get('additional_targets',[])}
            if not (targets & eligible) or a['language']!=language or a['review_status']=='retired': continue
            covered.update(targets)
            prefix=reference_prefix(refs[a['reference']])
            rows.append(prefix+[a['id'],str(a['revision']),a['scope'],*['Ja' if version_id(v) in a['applicable_versions'] else '' for v in VERSIONS],a['language'],a['comment'],a['recommended_action'],'; '.join(a['related_references']),a['merge_mode'],'','; '.join(a.get('additional_targets',[]))])
    for key in sorted(eligible-covered):
        rows.append(reference_prefix(refs[key])+['','','all','','','',language,'','','','append','',''])
    return sorted(rows,key=lambda row:(row[0],row[7]))

def make_manifest(catalog, store, rows):
    return {'schema_version':'1','catalog_revision':catalog['revision'],'store_revision':str(store['revision']),'exported_refs':json.dumps(sorted({r[0] for r in rows}),ensure_ascii=False),'reference_digest':digest(sorted({r[0]:r[:7] for r in rows}.values()))}

def apply_import(catalog, store, manifest, rows):
    if manifest.get('schema_version')!='1' or manifest.get('catalog_revision')!=catalog['revision']: raise ValueError('Reference catalogue revision mismatch')
    if manifest.get('store_revision')!=str(store['revision']): raise ValueError('Stale workbook: export again')
    allowed=set(json.loads(manifest['exported_refs'])); refs=ref_map(catalog)
    official={r[0]:r[:7] for r in rows_for(catalog,store)}
    if not allowed<=set(official) or manifest.get('reference_digest')!=digest(sorted(official[k] for k in allowed)): raise ValueError('Invalid manifest references')
    current={a['id']:dict(a) for a in store['assessments']}; seen=set(); pending=[]; counts=Counter()
    for n,row in enumerate(rows,2):
        if not any(row): continue
        if len(row)!=len(FIELDS): raise ValueError(f'Row {n}: wrong column count')
        r=dict(zip(FIELDS,row)); key=r['reference']
        if key not in allowed or key not in refs or row[:7]!=official[key]: raise ValueError(f'Row {n}: invalid or edited reference')
        ident=r['assessment_id']; action=r['action'].strip().lower()
        if action not in ('','retire'): raise ValueError(f'Row {n}: invalid action')
        if ident:
            if ident in seen or ident not in current: raise ValueError(f'Row {n}: invalid or duplicate assessment ID')
            seen.add(ident); old=current[ident]
            if old['review_status']=='retired' or old['reference']!=key or str(old['revision'])!=r['revision']: raise ValueError(f'Row {n}: revision/reference mismatch')
            if action=='retire':
                updated=dict(old,revision=old['revision']+1,review_status='retired'); pending.append(updated); counts['retired']+=1; continue
        else:
            old=None
            if action or r['revision']: raise ValueError(f'Row {n}: invalid new record')
        if not (r['comment'].strip() or r['recommended_action'].strip() or r['related_references'].strip() or r['additional_targets'].strip() or r['merge_mode'] in ('inherit','suppress')):
            if old: raise ValueError(f'Row {n}: blanking an existing assessment is not allowed; use retire')
            counts['empty']+=1; continue
        versions=[version_id(v) for v in VERSIONS if r[v].strip().lower() in ('ja','yes','true','1','x')]
        if any(r[v].strip().lower() not in ('','ja','yes','true','1','x','nei','no','false','0') for v in VERSIONS): raise ValueError(f'Row {n}: invalid version selection')
        scope=r['scope'].strip().lower(); available=refs[key]['available_versions']
        if scope not in ('all','selected') or (scope=='all' and versions) or (scope=='selected' and (not versions or not set(versions)<=set(available))): raise ValueError(f'Row {n}: invalid applicability')
        related=[x.strip() for x in r['related_references'].split(';') if x.strip()]
        if set(related)-set(refs): raise ValueError(f'Row {n}: unknown related reference')
        targets=sorted(set(x.strip() for x in r['additional_targets'].split(';') if x.strip()))
        targets=targets or (old or {}).get('additional_targets',[])
        if key in targets or any(x not in refs or refs[x]['dataset']!=refs[key]['dataset'] for x in targets): raise ValueError(f'Row {n}: invalid additional target')
        if scope=='selected' and any(not set(versions)<=set(refs[x]['available_versions']) for x in targets): raise ValueError(f'Row {n}: target does not support selected versions')
        if r['merge_mode'] not in ('append','replace','inherit','suppress') or not re.fullmatch(r'[a-z]{2,3}(?:-[A-Za-z0-9]+)*',r['language']): raise ValueError(f'Row {n}: invalid merge mode/language')
        payload={'reference':key,'scope':scope,'applicable_versions':versions,'language':r['language'],'comment':r['comment'] or (old or {}).get('comment',''),'recommended_action':r['recommended_action'] or (old or {}).get('recommended_action',''),'related_references':related or (old or {}).get('related_references',[]),'merge_mode':r['merge_mode'],'additional_targets':targets}
        if old and all(old.get(k)==v for k,v in payload.items()): counts['unchanged']+=1; continue
        if not old and any(all(a.get(k)==v for k,v in payload.items()) and a['review_status']!='retired' for a in list(current.values())+pending): counts['unchanged']+=1; continue
        pending.append(dict(payload,id=ident or 'assessment.'+key+'.'+uuid.uuid4().hex,revision=(old['revision']+1 if old else 1),review_status='draft')); counts['updated' if old else 'new']+=1
    for a in pending: current[a['id']]=a
    result={'schema_version':1,'revision':store['revision']+bool(pending),'assessments':sorted(current.values(),key=lambda a:a['id'])}
    return result,dict(counts),pending
