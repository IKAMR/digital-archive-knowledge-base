"""Shared canonical identities, digest and advisory resolution (standard library only)."""
import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path

VERSIONS = ('3.1', '4.0', '5.0')
VERSION_IDS = tuple('noark.5.'+v for v in VERSIONS)

def version_id(v):
    return v if v.startswith('noark.5.') else 'noark.5.'+v
def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def ref_map(catalog): return {r['reference']:r for r in catalog['references']}

DEFAULTS=('nb-NO','nn-NO')
ALIASES={'nb':'nb-NO','nn':'nn-NO','no-bm':'nb-NO','no-nn':'nn-NO','nb-no':'nb-NO','nn-no':'nn-NO'}
def normalize(tag):
    tag=tag.strip()
    if tag.lower() in ALIASES: return ALIASES[tag.lower()]
    if not re.fullmatch(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*',tag): raise ValueError('Invalid language tag')
    parts=tag.split('-'); return '-'.join([parts[0].lower(),*(p.upper() if len(p)==2 else p.title() if len(p)==4 else p.lower() for p in parts[1:])])
def lookup(assessment,language,fallback=()):
    if assessment.get('review_status')=='retired': return None
    for tag in (language,*fallback):
        tag=normalize(tag); t=assessment.get('translations',{}).get(tag)
        if t and t['review_status']=='approved': return {'language':tag,'fallback':tag!=normalize(language),'translation':t}
    return None

COMMON='profile.common'

def profile_id(value):
    if value in ('common', COMMON): return COMMON
    if value.startswith('profile.depot.'): value=value[len('profile.depot.'):]
    if not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}',value): raise ValueError('Invalid depot identifier')
    return 'profile.depot.'+value

def empty_assessments(): return {'schema_version':2,'revision':0,'assessments':[]}

def migrate(store):
    if store['schema_version']==2: return deepcopy(store)
    if store['schema_version']!=1: raise ValueError('Unsupported assessment schema')
    result=deepcopy(store); result['schema_version']=2
    for a in result['assessments']:
        lang=normalize(a.pop('language')); a['translations']={lang:{'comment':a.pop('comment'),'recommended_action':a.pop('recommended_action'),'revision':a['revision'],'review_status':a['review_status']}}
    return result

def applies(a,reference,version):
    return a.get('review_status')!='retired' and reference in [a['reference'],*a.get('additional_targets',[])] and (a['scope']=='all' or version in a['applicable_versions'])

def effective(common,depot,reference,language,version=None,fallback=(),include_drafts=False):
    """Return ordered advisory entries and suppressed IDs, not validation results."""
    lang=normalize(language)
    if version: version=version_id(version)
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
            if hit: out.append(dict(hit,id=a['id'],profile=profile,merge_mode=a['merge_mode'],reference=a['reference'],assessment_revision=a['revision'],scope=a['scope'],applicable_versions=list(a['applicable_versions']),related_references=list(a.get('related_references',[])),additional_targets=list(a.get('additional_targets',[]))))
        return out
    base=entries(common,COMMON); own=entries(depot,depot.get('profile','depot'))
    # A replacement or suppression affects only matching reference/version/language.
    override=any(e['merge_mode'] in ('replace','suppress') for e in own)
    return {'entries':([] if override else base)+[e for e in own if e['merge_mode'] in ('append','replace')], 'suppressed_ids':[e['id'] for e in base] if override else [], 'rules':[e for e in own if e['merge_mode'] in ('inherit','suppress')]}

