"""Isolated depot stores and advisory-only effective lookup."""
from pathlib import Path
from . import core
from dakm_consumer.contract import COMMON, profile_id, applies, effective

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

def inherited_rows(common,rows):
    keys={r[0] for r in rows}; langs={r[13] for r in rows}
    out=[['Reference','Assessment ID','Language','Scope','Versions','Comment','Recommended action','Status']]
    for a in common['assessments']:
        if a['review_status']=='retired': continue
        for key in sorted(keys & {a['reference'],*a.get('additional_targets',[])}):
            for lang,t in sorted(a['translations'].items()):
                if lang in langs: out.append([key,a['id'],lang,a['scope'],'; '.join(a['applicable_versions']),t['comment'],t['recommended_action'],t['review_status']])
    return out
