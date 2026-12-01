"""Isolated depot stores and advisory-only effective lookup."""
from pathlib import Path
import re
from . import core
from .languages import normalize, lookup

COMMON='profile.common'

def profile_id(value):
    if value in ('common', COMMON): return COMMON
    if value.startswith('profile.depot.'): value=value[len('profile.depot.'):]
    if not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}',value): raise ValueError('Invalid depot identifier')
    return 'profile.depot.'+value

def directory(root, profile):
    profile=profile_id(profile)
    if profile==COMMON: raise ValueError('Common profile has its own store')
    return Path(root)/profile.split('.')[-1]

def create(root, profile, name):
    profile=profile_id(profile); folder=directory(root,profile)
    if folder.exists(): raise ValueError('Depot directory already exists')
    if not name.strip(): raise ValueError('Depot name is required')
    folder.mkdir(parents=True,exist_ok=False)
    core.save(folder/'profile.json',{'schema_version':1,'id':profile,'name':name,'inherits_from':COMMON})
    save(folder/'assessments.json',core.empty_assessments(),profile)
    return profile

def load(root,profile):
    profile=profile_id(profile); folder=directory(root,profile)
    meta=core.read(folder/'profile.json')
    if meta.get('id')!=profile or meta.get('inherits_from')!=COMMON: raise ValueError('Depot profile identity mismatch')
    path=folder/'assessments.json'; store=core.read(path)
    if store.get('profile')!=profile: raise ValueError('Depot store identity mismatch')
    return path,core.migrate(store)

def save(path,store,profile):
    core.save(path,dict(store,profile=profile_id(profile)))

def bind_manifest(manifest,profile,store,common=None):
    return dict(manifest,profile=profile_id(profile),profile_digest=core.digest(store),common_digest=core.digest(common) if common is not None else '')

def check_manifest(manifest,profile,store,common):
    if manifest.get('profile')!=profile_id(profile): raise ValueError('Workbook profile mismatch; export a new a3 workbook')
    if manifest.get('profile_digest')!=core.digest(store): raise ValueError('Stale profile workbook')
    if manifest.get('common_digest') and manifest['common_digest']!=core.digest(common): raise ValueError('Common knowledge changed; export again')

def applies(a,reference,version):
    return a.get('review_status')!='retired' and reference in [a['reference'],*a.get('additional_targets',[])] and (a['scope']=='all' or version in a['applicable_versions'])

def effective(common,depot,reference,language,version=None,fallback=(),include_drafts=False):
    """Return ordered advisory entries and suppressed IDs, not validation results."""
    lang=normalize(language)
    if version: version=core.version_id(version)
    def entries(store,profile):
        out=[]
        for a in store['assessments']:
            if not applies(a,reference,version): continue
            hit=lookup(a,lang,fallback)
            if include_drafts and not hit:
                for tag in (lang,*map(normalize,fallback)):
                    t=a.get('translations',{}).get(tag)
                    if t and t.get('review_status') in ('draft','reviewed','approved'):
                        hit={'language':tag,'fallback':tag!=lang,'translation':t};break
            if hit: out.append(dict(hit,id=a['id'],profile=profile,merge_mode=a['merge_mode']))
        return out
    base=entries(common,COMMON); own=entries(depot,depot.get('profile','depot'))
    # A replacement or suppression affects only matching reference/version/language.
    override=any(e['merge_mode'] in ('replace','suppress') for e in own)
    return {'entries':([] if override else base)+[e for e in own if e['merge_mode'] in ('append','replace')], 'suppressed_ids':[e['id'] for e in base] if override else [], 'rules':[e for e in own if e['merge_mode'] in ('inherit','suppress')]}

def inherited_rows(common,rows):
    keys={r[0] for r in rows}; langs={r[13] for r in rows}
    out=[['Reference','Assessment ID','Language','Scope','Versions','Comment','Recommended action','Status']]
    for a in common['assessments']:
        if a['review_status']=='retired': continue
        for key in sorted(keys & {a['reference'],*a.get('additional_targets',[])}):
            for lang,t in sorted(a['translations'].items()):
                if lang in langs: out.append([key,a['id'],lang,a['scope'],'; '.join(a['applicable_versions']),t['comment'],t['recommended_action'],t['review_status']])
    return out
