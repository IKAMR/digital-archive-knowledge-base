"""Configurable language tags and explicit fallback."""
import re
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
