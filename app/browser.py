"""Read-only projection of the common knowledge base for the Qt browser."""
from collections import defaultdict
from dataclasses import dataclass
import re
from . import core, profiles
from .languages import normalize

DATASETS = {'pronom':'PRONOM / PUID', 'metadata':'Noark-metadata', 'requirements':'Noark-krav', 'valuesets':'Verdisett', 'values':'Standardverdier', 'concepts':'Faglige begreper', 'tests':'Tester og kontroller', 'workflow':'Arbeidsflyt', 'policies':'Retningslinjer', 'identification':'Identifikasjon', 'review':'Vurderingstemaer'}
STATUS = {'draft':'Utkast', 'reviewed':'Gjennomgått', 'approved':'Godkjent', 'retired':'Trukket tilbake', 'missing':'Ingen tekst'}

PUID = re.compile(r'(?:(?:pronom\.format\.))?(x-fmt|fmt)(?:/(\d*)?)?', re.IGNORECASE)


def short_key(key):
    return key.removeprefix('pronom.format.').removeprefix('noark.5.meta.')


def reference_sort_key(key):
    """Natural numeric ordering, preserving fmt and x-fmt namespaces."""
    return re.sub(r'\d+', lambda m: m.group().zfill(12), short_key(key).casefold())


def puid_namespace(key):
    match = PUID.fullmatch(key)
    return match.group(1).casefold() if match and match.group(2) else None


def reference_matches(reference, terms):
    key = reference['reference'].casefold()
    short = short_key(key)
    # short_key preserves metadata case elsewhere; here only the ID is casefolded.
    identity = key + ' ' + short + ' ' + reference['name'].casefold()
    for term in terms:
        match = PUID.fullmatch(term)
        if match:
            namespace, number = match.groups()
            if puid_namespace(key) != namespace:
                return False
            if number and short != namespace + '/' + number:
                return False
        elif term not in identity:
            return False
    return True


@dataclass(frozen=True)
class Entry:
    reference: dict
    assessments: tuple
    search_text: str

    def translations(self, language):
        lang = normalize(language)
        return tuple((a, a['translations'][lang]) for a in self.assessments if lang in a['translations'] and any(a['translations'][lang].get(k) for k in ('comment','recommended_action')))

    def statuses(self, language):
        return frozenset('retired' if a['review_status']=='retired' else t['review_status'] for a,t in self.translations(language)) or frozenset({'missing'})

class Browser:
    def __init__(self, catalog, store):
        store = core.migrate(store)
        if store.get('profile', profiles.COMMON) != profiles.COMMON:
            raise ValueError('GUI støtter bare felles datasett (profile.common).')
        refs = core.ref_map(catalog)
        if not refs:
            raise ValueError('Referansekatalogen mangler. Kjør init-catalog først.')
        index = defaultdict(list)
        for a in store['assessments']:
            for key in dict.fromkeys([a['reference'], *a.get('additional_targets', [])]):
                if key not in refs:
                    raise ValueError(f'Ukjent referanse i vurdering: {key}')
                index[key].append(a)
        self.entries = tuple(Entry(r, tuple(index[key]), core.text(r).casefold()) for key,r in sorted(refs.items(), key=lambda pair:reference_sort_key(pair[0])))
        self.assessment_count = len(store['assessments'])
        self.catalog_revision = catalog['revision']
        self.store_revision = store['revision']
        self.datasets = tuple(sorted({e.reference['dataset'] for e in self.entries}, key=lambda k: DATASETS.get(k,k).casefold()))
        self.languages = tuple(dict.fromkeys((*core.DEFAULTS, *sorted({lang for a in store['assessments'] for lang in a['translations']}))))

    @classmethod
    def load(cls, data):
        return cls(core.read(data/'catalog.json'), core.read(data/'assessments.json'))

    def select(self, dataset='all', query='', language='nb-NO', status='all', version='all',
               search_mode='fulltext', puid='all'):
        if search_mode not in ('reference','fulltext') or puid not in ('all','fmt','x-fmt'):
            raise ValueError('Unknown search mode or PUID filter')
        terms = query.casefold().split()
        result = []
        for e in self.entries:
            r = e.reference
            if dataset != 'all' and r['dataset'] != dataset: continue
            if puid != 'all' and (r['dataset'] != 'pronom' or puid_namespace(r['reference']) != puid): continue
            if version != 'all' and version not in r['available_versions']: continue
            statuses = e.statuses(language)
            if status == 'registered' and not (statuses - {'missing','retired'}): continue
            if status not in ('all','registered') and status not in statuses: continue
            if terms and search_mode == 'reference':
                if not reference_matches(r, terms): continue
            elif terms:
                haystack = e.search_text + ' ' + ' '.join(core.text(t).casefold() for _,t in e.translations(language))
                if not all(term in haystack for term in terms): continue
            result.append(e)
        return result


def approval_candidates(entries, language, status='all'):
    """Return unique nonempty drafts/reviewed translations from visible references."""
    found = {}
    if status not in ('all','registered','draft','reviewed'):
        return []
    for e in entries:
        for a,t in e.translations(language):
            s = 'retired' if a['review_status']=='retired' else t['review_status']
            if s not in ('draft','reviewed') or (status in ('draft','reviewed') and s!=status):
                continue
            if t['comment'].strip() or t['recommended_action'].strip():
                found[a['id']] = (a,t)
    return list(found.values())
