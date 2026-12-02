"""Common-profile exchange. Same row contract in XLSX, ODS and JSON.

A preview is bound to one catalogue/store snapshot. Only explicitly selected
assessment groups are committed; source approval/revision numbers are never
trusted as local approval. No network or depot operations.
"""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import json
import re
from uuid import uuid4
from . import core, editor, profiles, sheets
from .consumer import validate_store
from .languages import normalize

FORMATS = ('.xlsx', '.ods', '.json')
KIND = 'dakm.assessment-exchange'
SHARED = ('reference', 'scope', 'applicable_versions', 'related_references', 'merge_mode', 'additional_targets')
STATUSES = ('all', 'registered', 'missing', 'draft', 'reviewed', 'approved')
MODES = ('empty', 'existing', 'professional')


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def _text(t):
    return bool(t and (t.get('comment', '').strip() or t.get('recommended_action', '').strip()))


def _record_status(a, lang):
    t = a['translations'].get(lang)
    if a['review_status'] == 'retired' or (t and t['review_status'] == 'retired'):
        return 'retired'
    return t['review_status'] if _text(t) else 'missing'


def _source_label(s):
    if not isinstance(s, str) or len(s) > 200 or any(ord(c) < 32 for c in s):
        raise ValueError('Kilde/bidragsyter må være en kort tekst uten linjeskift.')
    return s.strip()


def export_rows(catalog, store, *, dataset='all', mode='existing', references=None,
                languages=core.DEFAULTS, status='all', contributor='', source=''):
    """Select by reference (including secondary targets) and translation status.

    references=None means all; an explicit empty selection is never all.
    A shared assessment appears only once per selected language.
    """
    store = validate_store(catalog, store, profiles.COMMON)
    refs = core.ref_map(catalog)
    if dataset != 'all' and dataset not in {r['dataset'] for r in refs.values()}:
        raise ValueError('Ukjent datasett.')
    if mode not in MODES or status not in STATUSES:
        raise ValueError('Ugyldig eksportmodus eller status.')
    langs = tuple(dict.fromkeys(normalize(x) for x in ([languages] if isinstance(languages, str) else languages)))
    if not langs:
        raise ValueError('Velg minst én målform.')
    selected = set(refs) if references is None else set(references)
    if selected - set(refs):
        raise ValueError('Ukjent valgt referanse.')
    eligible = {k for k in selected if dataset == 'all' or refs[k]['dataset'] == dataset}
    if not eligible:
        raise ValueError('Ingen referanser i utvalget.')
    rows = core.rows_for(catalog, store, dataset, 'empty' if mode == 'empty' else 'existing', sorted(eligible), langs)
    current = {a['id']: a for a in store['assessments']}
    output = []
    for row in rows:
        a = current.get(row[7])
        s = _record_status(a, row[13]) if a else 'missing'
        if s == 'retired' or (mode == 'professional' and s == 'missing'):
            continue
        if status == 'registered' and s == 'missing':
            continue
        if status not in ('all', 'registered') and s != status:
            continue
        output.append(row)
    if not output:
        raise ValueError('Ingen rader i utvalget.')
    ids = {r[7] for r in output if r[7]}
    manifest = profiles.bind_manifest(core.make_manifest(catalog, store, output), profiles.COMMON, store)
    manifest.update(exchange_version='1', contributor=_source_label(contributor), source=_source_label(source),
                    assessment_baselines=_json({i: {'revision': current[i]['revision'], 'digest': core.digest(current[i])} for i in sorted(ids)}),
                    selection=_json({'dataset': dataset, 'mode': mode, 'status': status, 'languages': list(langs)}))
    return output, manifest


def _protected(path, data):
    # Exchange files must never replace the authoritative stores or local history.
    p = Path(path).resolve(); data = Path(data).resolve()
    if p in (data/'catalog.json', data/'assessments.json') or data/'history' in p.parents:
        raise ValueError('Kan ikke overskrive katalog, vurderingsregister eller historikk.')


def write(path, catalog, rows, manifest, *, data=None, overwrite=False):
    path = Path(path)
    if path.suffix.lower() not in FORMATS:
        raise ValueError('Bruk XLSX, ODS eller JSON.')
    if data is not None:
        _protected(path, data)
    if path.exists() and not overwrite:
        raise ValueError('Filen finnes allerede. Bekreft overskriving eller velg et annet navn.')
    if path.suffix.lower() == '.json' and path.exists():
        old = core.read(path)
        if not isinstance(old, dict) or old.get('kind') != KIND:
            raise ValueError('Kan bare overskrive en eksisterende DAKM-utvekslingsfil i JSON-format.')
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name('.' + path.stem + '-' + uuid4().hex + path.suffix)
    try:
        if path.suffix.lower() == '.json':
            core.save(temp, {'kind': KIND, 'exchange_schema_version': 1, 'manifest': manifest,
                             'rows': [dict(zip(core.FIELDS, r)) for r in rows]})
        else:
            sheets.write(temp, rows, manifest, core.reference_rows(catalog, rows))
        if path.exists() and not overwrite:
            raise ValueError('Filen finnes allerede.')
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def read(path):
    path = Path(path)
    if path.suffix.lower() in ('.xlsx', '.ods'):
        return sheets.read(path)
    if path.suffix.lower() != '.json':
        raise ValueError('Bruk XLSX, ODS eller JSON.')
    obj = core.read(path)
    if not isinstance(obj, dict) or obj.get('kind') != KIND or obj.get('exchange_schema_version') != 1:
        raise ValueError('Ikke en DAKM-utvekslingsfil. Kunnskapspakker og interne JSON-registre kan ikke importeres her.')
    if not isinstance(obj.get('rows'), list) or not isinstance(obj.get('manifest'), dict):
        raise ValueError('Ugyldig JSON-utvekslingsfil.')
    result = []
    for row in obj['rows']:
        if not isinstance(row, dict) or set(row) != set(core.FIELDS) or not all(isinstance(v, str) for v in row.values()):
            raise ValueError('Ugyldig JSON-rad.')
        result.append([row[k] for k in core.FIELDS])
    if obj['manifest'].get('exchange_version') != '1':
        raise ValueError('Ukjent utvekslingsversjon.')
    return result, obj['manifest']


def _list(s):
    return sorted(set(v.strip() for v in s.split(';') if v.strip()))


def _shared(row, old=None):
    flags = [row[v].strip().casefold() for v in core.VERSIONS]
    yes = ('ja', 'yes', 'true', '1', 'x')
    if any(v not in (*yes, '', 'nei', 'no', 'false', '0') for v in flags):
        raise ValueError('Ugyldig versjonsvalg.')
    return {'reference': row['reference'], 'scope': row['scope'].strip().lower(),
            'applicable_versions': [core.version_id(v) for v, flag in zip(core.VERSIONS, flags) if flag in yes],
            'related_references': _list(row['related_references']) or (old or {}).get('related_references', []),
            'additional_targets': _list(row['additional_targets']) or (old or {}).get('additional_targets', []),
            'merge_mode': row['merge_mode']}


def _same_shared(a, b):
    return all((set(a[k]) == set(b[k]) if isinstance(a[k], list) else a[k] == b[k]) for k in SHARED)


def _match_texts(existing, proposed):
    return _same_shared(existing, proposed) and all(
        _record_status(existing, lang) not in ('missing', 'retired') and
        (existing['translations'][lang]['comment'], existing['translations'][lang]['recommended_action']) ==
        (t['comment'], t['recommended_action']) for lang, t in proposed['translations'].items())


@dataclass
class Item:
    key: str
    reference: str
    status: str
    before: dict | None
    after: dict | None
    incoming: dict
    reason: str = ''

    @property
    def selectable(self):
        return self.after is not None and self.status in ('new', 'updated', 'retired', 'conflict')


@dataclass
class Plan:
    catalog_digest: str
    store_digest: str
    package_digest: str
    manifest: dict
    items: list
    empty: int

    def counts(self):
        return dict(Counter([i.status for i in self.items]) + Counter({'empty': self.empty}))

    def apply(self, session, keys=None, *, accept_conflicts=()):
        session.assert_current()
        if core.digest(session.catalog) != self.catalog_digest or core.digest(session.store) != self.store_digest:
            raise ValueError('Forhåndsvisningen er foreldet. Les filen på nytt.')
        items = {i.key: i for i in self.items}
        selected = set(keys) if keys is not None else {i.key for i in self.items if i.selectable and i.status != 'conflict'}
        accepted = set(accept_conflicts)
        if selected - set(items) or accepted - selected:
            raise ValueError('Ugyldig importutvalg.')
        changes = []
        for key in sorted(selected):
            i = items[key]
            if not i.selectable or (i.status == 'conflict' and key not in accepted):
                raise ValueError('Konflikt eller ikke-valgbar rad må behandles før import.')
            changes.append(i)
        if not changes:
            return 0
        current = {a['id']: a for a in session.store['assessments']}
        for i in changes:
            a = i.after
            if i.before is None and a['id'] in current:
                raise ValueError('Duplikat av vurderings-ID.')
            # Prevent duplicates even when a batch contains two new source IDs.
            if a['review_status'] != 'retired' and any(x['id'] != a['id'] and x['review_status'] != 'retired' and
                    (_match_texts(x, a) or _match_texts(a, x)) for x in current.values()):
                raise ValueError('Utvalget ville opprette en duplikattekst. Velg én vurdering.')
            current[a['id']] = deepcopy(a)
        updated = dict(session.store, revision=session.store['revision'] + 1,
                       assessments=sorted(current.values(), key=lambda a: a['id']))
        updated = validate_store(session.catalog, updated, profiles.COMMON)
        # Local audit only (datasets/history is Git-ignored). Write before commit;
        # the after digest links the receipt to the actual store/history revision.
        audit = session.data/'history'/('exchange-' + uuid4().hex + '.json')
        core.save(audit, {'kind': KIND, 'time_utc': datetime.now(timezone.utc).isoformat(),
                          'contributor': self.manifest.get('contributor', ''), 'source': self.manifest.get('source', ''),
                          'package_digest': self.package_digest, 'before_digest': self.store_digest,
                          'after_digest': core.digest(updated), 'store_revision': updated['revision'],
                          'changes': [{'source_key': i.key, 'local_id': i.after['id'], 'reference': i.reference,
                                       'status': i.status, 'source_revision': i.incoming.get('revision'),
                                       'languages': sorted(i.incoming.get('texts', {}))} for i in changes]})
        try:
            session.commit(updated)
        except Exception:
            audit.unlink(missing_ok=True)
            raise
        return len(changes)


def preview(catalog, store, rows, manifest):
    store = validate_store(catalog, store, profiles.COMMON)
    if not isinstance(manifest, dict) or not all(isinstance(v, str) for v in manifest.values()):
        raise ValueError('Ugyldig manifest.')
    if manifest.get('schema_version') != '2' or manifest.get('profile') != profiles.COMMON:
        raise ValueError('Kun DAKM v2-registreringer fra felles profil kan importeres.')
    if manifest.get('catalog_revision') != catalog['revision']:
        raise ValueError('Referansekatalogen er forskjellig. Bruk samme kildeversjoner og bygg katalog på nytt.')
    modern = manifest.get('exchange_version') == '1'
    if 'exchange_version' in manifest and not modern:
        raise ValueError('Ukjent utvekslingsversjon.')
    if manifest.get('common_digest'):
        raise ValueError('Arvede depotdata kan ikke importeres i felles profil.')
    if not modern:
        profiles.check_manifest(manifest, profiles.COMMON, store, store)
        if manifest.get('store_revision') != str(store['revision']):
            raise ValueError('Stale workbook: export again')
    baselines = json.loads(manifest.get('assessment_baselines', '{}')) if modern else {}
    if not isinstance(baselines, dict) or any(not isinstance(v, dict) or type(v.get('revision')) is not int or
            v['revision'] < 1 or not isinstance(v.get('digest'), str) or not re.fullmatch(r'[0-9a-f]{64}', v['digest'])
            for v in baselines.values()):
        raise ValueError('Ugyldige vurderingsrevisjoner i manifest.')
    _source_label(manifest.get('contributor', '')); _source_label(manifest.get('source', ''))
    refs = core.ref_map(catalog); allowed = set(json.loads(manifest['exported_refs']))
    if not allowed <= set(refs) or manifest.get('reference_digest') != core.digest(sorted(core.reference_prefix(refs[k]) for k in allowed)):
        raise ValueError('Ugyldige referanser i manifest.')
    langs = set(json.loads(manifest['languages']))
    current = {a['id']: a for a in store['assessments']}
    groups = {}; empty = 0
    for n, values in enumerate(rows, 2):
        if not any(values):
            continue
        if len(values) != len(core.FIELDS) or not all(isinstance(v, str) for v in values):
            raise ValueError(f'Rad {n}: ugyldig kolonneverdi.')
        r = dict(zip(core.FIELDS, values)); key = r['reference']; lang = normalize(r['language']); ident = r['assessment_id']; old = current.get(ident)
        if key not in allowed or values[:7] != core.reference_prefix(refs[key]) or lang not in langs:
            raise ValueError(f'Rad {n}: endret referanse eller ugyldig målform.')
        if ident:
            if (old and old['reference'] != key) or (not old and not ident.startswith('assessment.' + key + '.')):
                raise ValueError(f'Rad {n}: ugyldig vurderings-ID.')
            if modern:
                if ident not in baselines or str(baselines[ident]['revision']) != r['revision']:
                    raise ValueError(f'Rad {n}: vurderingsrevisjonen er endret.')
            elif not old or str(old['revision']) != r['revision']:
                raise ValueError(f'Rad {n}: vurderingsrevisjonen er endret.')
        elif r['revision']:
            raise ValueError(f'Rad {n}: ny tekst skal ikke ha revisjonsnummer.')
        if r['action'] not in ('', 'retire') or (r['action'] and not old):
            raise ValueError(f'Rad {n}: ugyldig handling.')
        if r['merge_mode'] not in ('append', 'replace'):
            raise ValueError(f'Rad {n}: ugyldig sammenslåingsmodus for felles profil.')
        if not (r['comment'].strip() or r['recommended_action'].strip() or r['action']):
            empty += 1
            continue  # Blank rows never erase texts or change shared scope.
        shared = _shared(r, old)
        group_key = ident or 'new:' + core.digest(shared)
        group = groups.setdefault(group_key, {'shared': shared, 'texts': {}, 'seen': set(), 'retire': False, 'ident': ident, 'revision': r['revision']})
        if not _same_shared(shared, group['shared']) or lang in group['seen']:
            raise ValueError(f'Rad {n}: duplikat av målform eller motstridende virkeområde.')
        group['seen'].add(lang)
        if r['action'] == 'retire':
            group['retire'] = True
        else:
            # Preserve existing individual cells when blank, consistent with legacy workbooks.
            t = (old or {}).get('translations', {}).get(lang, {})
            group['texts'][lang] = (r['comment'] or t.get('comment', ''), r['recommended_action'] or t.get('recommended_action', ''))
    items = []
    for key, g in groups.items():
        ident = g['ident']; shared = g['shared']; old = current.get(ident); ref = shared['reference']
        stale = bool(old and modern and baselines[ident]['digest'] != core.digest(old))
        incoming = {'revision': g['revision'], 'shared': shared, 'texts': g['texts'], 'retire': g['retire']}
        if old and old['review_status'] == 'retired':
            items.append(Item(key, ref, 'conflict', old, None, incoming, 'Vurderingen er trukket tilbake. Kan ikke gjenopprettes ved import.')); continue
        if g['retire']:
            if stale:
                items.append(Item(key, ref, 'conflict', old, None, incoming, 'Tilbaketrekking krever gjeldende revisjon.')); continue
            a = dict(old, review_status='retired', revision=old['revision']+1)
            items.append(Item(key, ref, 'retired', old, a, incoming, 'Hele vurderingen trekkes tilbake.')); continue
        if old and any(old['translations'].get(lang, {}).get('review_status') == 'retired' for lang in g['texts']):
            items.append(Item(key, ref, 'conflict', old, None, incoming, 'Tilbaketrukket målform kan ikke importeres på nytt.')); continue
        # Reuse a7 validation and per-language draft/revision rules; operate on a
        # one-record store to avoid copying unrelated records for every row.
        mini = dict(core.empty_assessments(), assessments=[old] if old else [])
        updated, local_id, changed = editor.edit_assessment(catalog, mini, ref, ident=ident if old else None,
                scope=shared['scope'], versions=shared['applicable_versions'], targets=shared['additional_targets'],
                related=shared['related_references'], texts=g['texts'])
        a = editor.record(updated, local_id)
        if a['merge_mode'] != shared['merge_mode']:
            a = deepcopy(a); a['merge_mode'] = shared['merge_mode']
            if old:
                a['revision'] = old['revision']+1; a['review_status'] = 'draft'
                for lang,t in a['translations'].items():
                    if t['review_status'] != 'retired':
                        t['review_status'] = 'draft'; t['revision'] = old['translations'].get(lang, {}).get('revision',0)+1
            changed = True
        if not old and ident:
            a = dict(a, id=ident)
        validate_store(catalog, dict(core.empty_assessments(), assessments=[a]), profiles.COMMON)
        if old and not changed:
            items.append(Item(key, ref, 'unchanged', old, None, incoming)); continue
        if not old:
            same = next((x for x in current.values() if x['review_status'] != 'retired' and _match_texts(x, a)), None)
            if same:
                items.append(Item(key, ref, 'unchanged', same, None, incoming, 'Identisk tekst finnes allerede.')); continue
            # Do not silently merge a new identity into a distinct existing text.
            overlap = next((x for x in current.values() if x['review_status'] != 'retired' and _same_shared(x, a) and
                           any(_record_status(x, lang) not in ('missing','retired') and
                               (x['translations'][lang]['comment'],x['translations'][lang]['recommended_action']) ==
                               (t['comment'],t['recommended_action']) for lang,t in a['translations'].items())), None)
            if overlap:
                items.append(Item(key, ref, 'conflict', overlap, None, incoming, 'Delvis duplikat med annen ID. Rediger eksisterende vurdering.')); continue
        items.append(Item(key, ref, 'conflict' if stale else 'updated' if old else 'new', old, a, incoming,
                          'Lokal vurdering avviker fra kilderevisjonen. Sammenlign før eventuell eksplisitt overstyring.' if stale else ''))
    return Plan(core.digest(catalog), core.digest(store), core.digest({'rows':rows,'manifest':manifest}), manifest, items, empty)
