"""Read-only, standard-library consumer interface for DWM and other applications."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import re
from . import contract as core
from . import contract as profiles
from .contract import normalize

BUNDLE_SCHEMA = 1
BASELINE = {'pronom': 2571, 'metadata_versions': {'noark.5.3.1': 158, 'noark.5.4.0': 158, 'noark.5.5.0': 159}, 'kdrs': 60, 'arkade5': 54}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def catalogue_report(catalog, strict=False):
    require(catalog.get('schema_version') == 1, 'Unsupported catalogue schema')
    refs = catalog['references']; require(isinstance(refs,list) and refs, 'Empty catalogue: run init-catalog')
    require(catalog.get('revision') == core.digest({k:v for k,v in catalog.items() if k!='revision'}), 'Catalogue digest mismatch')
    keys = set(); counts = Counter(); metadata = Counter(); test_counts = Counter(); warnings=[]
    for r in refs:
        key=r['reference']; require(isinstance(key,str) and key and key not in keys, 'Duplicate or invalid reference: '+str(key)); keys.add(key)
        kind=r['dataset']; counts[kind]+=1
        require(all(isinstance(r[k],str) for k in ('name','version','category','mime')), 'Invalid reference fields: '+key)
        require(isinstance(r['sources'],list) and r['sources'] and all(isinstance(s,str) and s for s in r['sources']), 'Missing reference sources: '+key)
        versions=r['available_versions']; require(isinstance(versions,list) and len(versions)==len(set(versions)) and set(versions)<=set(core.VERSION_IDS), 'Invalid reference versions: '+key)
        defs=r['definitions']; require(isinstance(defs,dict) and set(defs)==(set(versions) or {'general'}), 'Invalid reference definitions: '+key)
        if kind=='pronom': require(re.fullmatch(r'pronom\.format\.(?:x-)?fmt/\d+',key), 'Invalid PUID: '+key)
        if kind=='metadata':
            require(re.fullmatch(r'noark\.5\.meta\.M\d{3}',key), 'Invalid metadata key: '+key)
            for v in versions:
                if defs[v].get('details',{}).get('xsd'): metadata[v]+=1
        if key.startswith('test.kdrs.'): test_counts['kdrs']+=1
        if key.startswith('test.arkade5.'): test_counts['arkade5']+=1
    sources=catalog['sources']; require(isinstance(sources,dict), 'Invalid catalogue sources')
    for key,source in sources.items():
        require(re.fullmatch(r'[0-9a-f]{64}',source.get('sha256','')), 'Invalid source SHA-256: '+key)
    for name in ('pronom','dwm','noark_reference'):
        rev=catalog['source_revisions'].get(name)
        if not isinstance(rev,str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',rev): warnings.append('Missing or invalid source Git revision: '+name)
    coverage={'pronom':counts['pronom'],'metadata_versions':dict(metadata),'kdrs':test_counts['kdrs'],'arkade5':test_counts['arkade5']}
    gaps=[]
    for k in ('pronom','kdrs','arkade5'):
        if coverage[k]<BASELINE[k]: gaps.append(f'{k}: {coverage[k]} < {BASELINE[k]}')
    for v,n in BASELINE['metadata_versions'].items():
        if metadata[v]<n: gaps.append(f'{v}: {metadata[v]} < {n} XSD identifiers')
    if strict: require(not gaps and not warnings, 'Baseline coverage/source revision check failed: '+ '; '.join(gaps+warnings))
    return {'catalog_revision':catalog['revision'],'counts':dict(sorted(counts.items())), 'coverage':coverage,'baseline_gaps':gaps,'warnings':warnings,'source_revisions':catalog['source_revisions'],'requirements_coverage':'partial; baseline is not normative completeness'}

def validate_store(catalog,store,profile):
    store=core.migrate(store); profile=profiles.profile_id(profile)
    require(store.get('profile',profiles.COMMON)==profile, 'Store profile mismatch')
    require(type(store['revision']) is int and store['revision']>=0,'Invalid store revision')
    refs=core.ref_map(catalog); seen=set()
    for a in store['assessments']:
        ident=a['id']; require(isinstance(ident,str) and ident and ident not in seen,'Duplicate assessment ID'); seen.add(ident)
        targets=[a['reference'],*a['additional_targets']]; require(len(set(targets))==len(targets) and set(targets+a['related_references'])<=set(refs),'Unknown or duplicate assessment reference: '+ident)
        require(len({refs[k]['dataset'] for k in targets})==1,'Mixed target datasets: '+ident)
        require(a['scope'] in ('all','selected'),'Invalid scope: '+ident)
        versions=a['applicable_versions']; require(len(set(versions))==len(versions) and set(versions)<=set(core.VERSION_IDS),'Invalid versions: '+ident)
        if a['scope']=='all': require(not versions,'All scope cannot contain selected versions: '+ident)
        if a['scope']=='selected': require(bool(versions) and all(set(versions)<=set(refs[k]['available_versions']) for k in targets),'Invalid applicability: '+ident)
        require(a['merge_mode'] in (('append','replace') if profile==profiles.COMMON else ('append','replace','inherit','suppress')),'Invalid merge mode: '+ident)
        require(type(a['revision']) is int and a['revision']>=1,'Invalid assessment revision')
        require(a['review_status'] in ('draft','reviewed','approved','retired'),'Invalid assessment status')
        require(isinstance(a['translations'],dict) and a['translations'],'Missing translations')
        for lang,t in a['translations'].items():
            require(normalize(lang)==lang,'Noncanonical language: '+lang)
            require(t['review_status'] in ('draft','reviewed','approved','retired'),'Invalid translation status')
            require(type(t['revision']) is int and t['revision']>=1,'Invalid translation revision')
            require(isinstance(t['comment'],str) and isinstance(t['recommended_action'],str),'Invalid translation text')
    return store

def approved_store(store):
    result={k:deepcopy(store[k]) for k in ('schema_version','revision','profile') if k in store}; result['assessments']=[]
    for a in store['assessments']:
        if a['review_status']=='retired': continue
        translations={k:{f:deepcopy(t[f]) for f in ('comment','recommended_action','revision','review_status')} for k,t in a['translations'].items() if t['review_status']=='approved'}
        if translations:
            public={k:deepcopy(a[k]) for k in ('id','reference','revision','scope','applicable_versions','related_references','merge_mode','review_status','additional_targets')}
            result['assessments'].append(dict(public,translations=translations))
    return result

def build_bundle(catalog,common,depot=None,profile='common',strict=False,*,producer_version='standalone'):
    # The producer supplies its release; the consumer never imports app.
    require(isinstance(producer_version,str) and bool(producer_version.strip()), 'Invalid producer version')
    report=catalogue_report(catalog,strict); profile=profiles.profile_id(profile)
    common=validate_store(catalog,common,profiles.COMMON)
    if profile==profiles.COMMON: require(depot is None,'Common package cannot include depot data')
    else: require(depot is not None,'Selected depot store is required'); depot=validate_store(catalog,depot,profile)
    bundle={'bundle_schema_version':BUNDLE_SCHEMA,'producer_version':producer_version,'profile':profile,'catalog':deepcopy(catalog),'common':approved_store(common),'depot':approved_store(depot) if depot is not None else None,'coverage':report,'visibility':'local-private' if depot is not None else 'common','assessment_policy':'approved-translations-only'}
    bundle['bundle_revision']=core.digest(bundle)
    return bundle

class KnowledgeBase:
    """Load once; look up many references without spreadsheet libraries or network."""
    def __init__(self,bundle):
        require(bundle.get('bundle_schema_version')==BUNDLE_SCHEMA,'Unsupported bundle schema')
        require(bundle.get('bundle_revision')==core.digest({k:v for k,v in bundle.items() if k!='bundle_revision'}),'Bundle digest mismatch')
        self.bundle=deepcopy(bundle); self.profile=profiles.profile_id(bundle['profile']); self.revision=bundle['bundle_revision']; self.catalog=self.bundle['catalog']; report=catalogue_report(self.catalog)
        require(bundle['profile']==self.profile,'Noncanonical bundle profile')
        require(bundle.get('assessment_policy')=='approved-translations-only','Unsupported assessment policy')
        require(bundle.get('coverage')==report,'Inconsistent coverage report')
        require(bundle.get('visibility')==('common' if self.profile==profiles.COMMON else 'local-private'),'Invalid bundle visibility')
        self.refs=core.ref_map(self.bundle['catalog']); self.common=validate_store(self.catalog,self.bundle['common'],profiles.COMMON)
        self.depot=self.bundle['depot']; require((self.depot is None)==(self.profile==profiles.COMMON),'Bundle profile/store mismatch')
        if self.depot is not None: self.depot=validate_store(self.catalog,self.depot,self.profile)
        for store in (self.common,self.depot):
            if store is not None: require(store==approved_store(store),'Bundle contains unapproved content')
        self._common=self._index(self.common); self._depot=self._index(self.depot or core.empty_assessments())
    @staticmethod
    def _index(store):
        index={}
        for a in store['assessments']:
            for key in [a['reference'],*a['additional_targets']]: index.setdefault(key,[]).append(a)
        return index
    @classmethod
    def load(cls,path): return cls(core.read(Path(path)))
    def lookup(self,reference,language='NO-BM',version=None,fallback=()):
        if re.fullmatch(r'(?:x-)?fmt/\d+',reference): reference='pronom.format.'+reference
        if reference.upper()=='UNKNOWN': reference='identification.status.unknown'
        if re.fullmatch(r'M\d{3}',reference): reference='noark.5.meta.'+reference
        if reference.startswith(('arkade5.','kdrs.','dwm.')): reference='test.'+reference
        lang=normalize(language); fallback=tuple(normalize(x) for x in fallback)
        v=core.version_id(version) if version else None
        if v: require(v in core.VERSION_IDS,'Unsupported Noark version')
        r=self.refs.get(reference)
        result={'reference':reference,'found':r is not None,'requested_language':lang,'noark_version':v,'profile':self.profile,'bundle_revision':self.revision,'catalog_revision':self.catalog['revision'],'advisory_only':True,'entries':[],'suppressed_ids':[],'rules':[],'definition':None}
        if not r: return result
        versions=r['available_versions']; result['available_versions']=list(versions)
        if versions and v and v not in versions: result['applicable']=False; return result
        result['applicable']=True; result['definition']=deepcopy(r['definitions'].get(v or 'general') or r['definitions'].get('general')); result['reference_data']=deepcopy(r)
        def subset(index,profile):
            return {'profile':profile,'assessments':[a for a in index.get(reference,[]) if not (a['scope']=='selected' and not v)]}
        result.update(deepcopy(profiles.effective(subset(self._common,profiles.COMMON),subset(self._depot,self.profile),reference,lang,v,fallback)))
        return result
    def lookup_many(self,references,language='NO-BM',version=None,fallback=()):
        return [self.lookup(ref,language,version,fallback) for ref in references]
