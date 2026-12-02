"""DAKM producer adapter; standalone consumer lives in dakm_consumer."""
from dakm_consumer import (BUNDLE_SCHEMA, BASELINE, KnowledgeBase,
                           catalogue_report, validate_store, approved_store,
                           build_bundle as _build_bundle)
from .version import VERSION


def build_bundle(catalog, common, depot=None, profile='common', strict=False):
    """Build the unchanged schema-1 bundle with the current DAKM release."""
    return _build_bundle(catalog, common, depot, profile, strict,
                         producer_version=VERSION)
