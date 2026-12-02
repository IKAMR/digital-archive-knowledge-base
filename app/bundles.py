"""Shared safe bundle-output service for CLI and Qt; never modifies stores."""
from collections import Counter
from pathlib import Path
from . import consumer, core, profiles


def summary(bundle):
    records = bundle['common']['assessments']
    return dict(references=len(bundle['catalog']['references']),
                assessments=len(records),
                translations=dict(sorted(Counter(lang for a in records
                                                 for lang in a['translations']).items())),
                store_revision=bundle['common']['revision'],
                bundle_revision=bundle['bundle_revision'])


def check_destination(path, profile, protected=(), *, overwrite=False):
    path = Path(path)
    if path.suffix.lower() != '.json':
        raise ValueError('Use a .json bundle filename')
    target = path.resolve()
    if target in {Path(p).resolve() for p in protected}:
        raise ValueError('Bundle cannot overwrite catalogue or assessment store')
    if path.exists():
        if not overwrite:
            raise ValueError('Bundle already exists; explicit overwrite required')
        # Never replace a contribution, source store or arbitrary JSON file.
        previous = consumer.KnowledgeBase.load(path)
        if previous.profile != profiles.profile_id(profile):
            raise ValueError('Bundle cannot overwrite another profile')
    return path


def write(path, bundle, protected=(), *, overwrite=False):
    consumer.KnowledgeBase(bundle)
    path = check_destination(path, bundle['profile'], protected, overwrite=overwrite)
    core.save(path, bundle)
    return path


def prepare_common(session):
    session.assert_current()
    return consumer.build_bundle(session.catalog, session.store, strict=True)


def write_common(session, path, bundle, *, overwrite=False):
    """Reject stale previews, including an approval made after preview."""
    session.assert_current()
    if (bundle['profile'] != profiles.COMMON or
        bundle['catalog'] != session.catalog or
        bundle['common'] != consumer.approved_store(session.store)):
        raise ValueError('Kunnskapspakken samsvarer ikke med gjeldende felles datasett.')
    if bundle['coverage']['baseline_gaps'] or bundle['coverage']['warnings']:
        raise ValueError('Kunnskapspakken har ikke bestatt streng katalogkontroll.')
    return write(path, bundle, (session.data/'catalog.json', session.data/'assessments.json'),
                 overwrite=overwrite)
