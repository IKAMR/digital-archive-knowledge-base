"""Explicit local approval, with revision checking. No remote publication or auth."""
from copy import deepcopy
from .languages import normalize
from .consumer import validate_store


def approve_many(catalog, store, profile, requests):
    """Validate every (id, language, assessment rev, translation rev) before any changes.

    Multiple translations of one assessment may be approved in one transaction.
    Each changed translation and assessment advances once; the store advances once.
    """
    store = validate_store(catalog, store, profile)
    result = deepcopy(store)
    index = {a['id']: a for a in result['assessments']}
    seen, pending = set(), []
    for ident, language, assessment_revision, translation_revision in requests:
        lang = normalize(language)
        key = (ident, lang)
        if key in seen:
            raise ValueError('Duplicate approval request')
        seen.add(key)
        a = index.get(ident)
        if a is None or a['review_status'] == 'retired':
            raise ValueError('Unknown or retired assessment')
        t = a['translations'].get(lang)
        if not t or t['review_status'] == 'retired':
            raise ValueError('Unknown or retired translation')
        if a['revision'] != assessment_revision or t['revision'] != translation_revision:
            raise ValueError('Stale assessment or translation revision; inspect again')
        if t['review_status'] == 'approved':
            continue
        if not any((t['comment'].strip(), t['recommended_action'].strip())) and a['merge_mode'] not in ('inherit','suppress'):
            raise ValueError('Cannot approve empty assessment text')
        pending.append((a, t))
    if not pending:
        return store, 0
    changed = set()
    for a, t in pending:
        t['review_status'] = 'approved'
        t['revision'] += 1
        changed.add(a['id'])
    for ident in changed:
        a = index[ident]
        a['revision'] += 1
        a['review_status'] = 'approved' if all(t['review_status'] == 'approved' for t in a['translations'].values()) else 'draft'
    result['revision'] += 1
    return validate_store(catalog, result, profile), len(pending)


def approve(catalog, store, profile, assessment_id, language, assessment_revision, translation_revision):
    updated, count = approve_many(catalog, store, profile, [(assessment_id, language, assessment_revision, translation_revision)])
    return updated, bool(count)
