"""Explicit local approval, with revision checking. No remote publication or auth."""
from copy import deepcopy
from .languages import normalize
from .consumer import validate_store

def approve(catalog,store,profile,assessment_id,language,assessment_revision,translation_revision):
    store=validate_store(catalog,store,profile)
    result=deepcopy(store); lang=normalize(language)
    a=next((x for x in result['assessments'] if x['id']==assessment_id),None)
    if a is None or a['review_status']=='retired': raise ValueError('Unknown or retired assessment')
    t=a['translations'].get(lang)
    if not t or t['review_status']=='retired': raise ValueError('Unknown or retired translation')
    if a['revision']!=assessment_revision or t['revision']!=translation_revision: raise ValueError('Stale assessment or translation revision; inspect again')
    if t['review_status']=='approved': return store,False
    if not any((t['comment'].strip(),t['recommended_action'].strip())) and a['merge_mode'] not in ('inherit','suppress'): raise ValueError('Cannot approve empty assessment text')
    t['review_status']='approved'; t['revision']+=1; a['revision']+=1
    a['review_status']='approved' if all(x['review_status']=='approved' for x in a['translations'].values()) else 'draft'
    result['revision']+=1
    return result,True
