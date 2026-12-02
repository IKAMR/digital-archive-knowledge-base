"""Common assessment editing, validation, optimistic revision checks and history.

No catalogue changes, depot writes or publication. Single-writer local alpha.
"""
from copy import deepcopy
from pathlib import Path
from uuid import uuid4
from . import core, profiles, review
from .consumer import validate_store
from .languages import normalize


def record(store, ident):
    return next((a for a in store['assessments'] if a['id'] == ident), None)


def has_text(t):
    return bool(t and (t['comment'].strip() or t['recommended_action'].strip()))


def edit_assessment(catalog, store, reference, *, ident=None, scope=None,
                    versions=None, targets=None, related=None, texts):
    """Return a new store and identity; only supplied languages are edited.

    New/changed texts are drafts. Shared changes invalidate active translations.
    Empty new language tabs do not create records. Existing whole translations
    cannot be erased; retirement remains an explicit CLI operation.
    """
    store = validate_store(catalog, store, profiles.COMMON)
    refs = core.ref_map(catalog)
    if reference not in refs:
        raise ValueError('Ukjent hovedreferanse.')
    old = record(store, ident) if ident else None
    if ident and (not old or old['reference'] != reference or old['review_status'] == 'retired'):
        raise ValueError('Ukjent, endret eller tilbaketrukket vurdering.')
    supplied = {}
    for language, pair in texts.items():
        lang = normalize(language)
        if lang in supplied:
            raise ValueError('Duplikat av målform.')
        comment, action = pair
        if not isinstance(comment, str) or not isinstance(action, str):
            raise ValueError('Tekstfeltene må være tekst.')
        supplied[lang] = (comment, action)
    prior = old or {}
    fields = dict(reference=reference, scope=scope if scope is not None else prior.get('scope','all'),
                  applicable_versions=list(versions if versions is not None else prior.get('applicable_versions', [])),
                  additional_targets=list(targets if targets is not None else prior.get('additional_targets', [])),
                  related_references=list(related if related is not None else prior.get('related_references', [])),
                  merge_mode=prior.get('merge_mode','append'))
    # Ordering of reference lists is not an editorial change by itself.
    for field in ('applicable_versions', 'additional_targets', 'related_references'):
        vals = fields[field]
        if len(vals) != len(set(vals)):
            raise ValueError('Duplikat i ' + field)
        if old and set(vals) == set(old[field]):
            fields[field] = deepcopy(old[field])
        else:
            fields[field] = sorted(vals)
    a = deepcopy(old) if old else dict(id='assessment.' + reference + '.' + uuid4().hex,
                                        revision=0, review_status='draft', translations={})
    shared_changed = bool(old and any(a[k] != v for k, v in fields.items()))
    a.update(fields)
    changed = not old or shared_changed
    for lang in set(a['translations']) | set(supplied):
        t = a['translations'].get(lang)
        pair = supplied.get(lang, (t['comment'], t['recommended_action']) if t else ('', ''))
        nonempty = any(s.strip() for s in pair)
        if t and t['review_status'] == 'retired':
            if pair != (t['comment'], t['recommended_action']):
                raise ValueError('Tilbaketrukket målform kan ikke redigeres.')
            continue
        if not t and not nonempty:
            continue
        if t and not nonempty and has_text(t):
            raise ValueError('En eksisterende målform kan ikke tømmes helt.')
        text_changed = not t or pair != (t['comment'], t['recommended_action'])
        if text_changed or shared_changed:
            a['translations'][lang] = dict(t or {}, comment=pair[0], recommended_action=pair[1],
                                          revision=(t['revision'] if t else 0)+1, review_status='draft')
            changed = True
    if not any(has_text(t) and t['review_status'] != 'retired' for t in a['translations'].values()):
        raise ValueError('Skriv minst én faglig tekst eller ett anbefalt tiltak.')
    if not changed:
        return store, a['id'], False
    if not old:
        def signature(x):
            return ({k: x[k] for k in fields}, {lang:(t['comment'], t['recommended_action'])
                    for lang,t in x['translations'].items()})
        if any(x['review_status'] != 'retired' and signature(x) == signature(a) for x in store['assessments']):
            raise ValueError('En identisk vurdering finnes allerede.')
    a['revision'] += 1
    a['review_status'] = 'draft'
    result = deepcopy(store)
    result['assessments'] = sorted([x for x in result['assessments'] if x['id'] != a['id']] + [a], key=lambda x:x['id'])
    result['revision'] += 1
    return validate_store(catalog, result, profiles.COMMON), a['id'], True


class Session:
    """A snapshot of the existing common JSON store, with stale-save rejection."""
    def __init__(self, data):
        self.data = Path(data)
        self.catalog = core.read(self.data/'catalog.json')
        if not self.catalog['references']:
            raise ValueError('Referansekatalogen mangler. Kjør init-catalog først.')
        self.store = validate_store(self.catalog, core.read(self.data/'assessments.json'), profiles.COMMON)
        self._catalog_digest = core.digest(self.catalog)
        self._store_digest = core.digest(self.store)

    def assert_current(self):
        if (core.digest(core.read(self.data/'catalog.json')) != self._catalog_digest or
                core.digest(core.migrate(core.read(self.data/'assessments.json'))) != self._store_digest):
            raise ValueError('Datasettet er endret på disk. Avbryt og bruk Last på nytt før du redigerer igjen.')

    def commit(self, updated):
        self.assert_current()
        if updated == self.store:
            return False
        updated = validate_store(self.catalog, updated, profiles.COMMON)
        if updated['revision'] != self.store['revision'] + 1:
            raise ValueError('Ugyldig lagringsrevisjon.')
        folder = self.data/'history'
        path = folder/f'revision-{self.store["revision"]:08}.json'
        if path.exists() and core.digest(core.read(path)) != self._store_digest:
            # Preserve divergent history after e.g. a Git branch change.
            path = folder/f'revision-{self.store["revision"]:08}-{self._store_digest}.json'
        if not path.exists():
            core.save(path, self.store)
        core.save(self.data/'assessments.json', updated)
        self.store = updated
        self._store_digest = core.digest(updated)
        return True

    def edit(self, reference, **kwargs):
        updated, ident, changed = edit_assessment(self.catalog, self.store, reference, **kwargs)
        self.commit(updated)
        return ident, changed

    def approve(self, requests):
        updated, count = review.approve_many(self.catalog, self.store, profiles.COMMON, requests)
        self.commit(updated)
        return count

    def history(self, ident):
        """Return distinct record snapshots, latest first; no restore or writes."""
        result = []
        seen = set()
        def add(store, source):
            a = record(core.migrate(store), ident)
            if a and core.digest(a) not in seen:
                seen.add(core.digest(a))
                result.append((store['revision'], source, a))
        add(self.store, 'Gjeldende')
        for path in sorted((self.data/'history').glob('revision-*.json'), reverse=True):
            st = core.read(path)
            if st.get('profile', profiles.COMMON) == profiles.COMMON:
                add(st, path.name)
        return result
