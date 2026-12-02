# DAKM consumer contract (a4)

DAKM produces a portable JSON knowledge bundle, schema 1. DWM, SWM and other consumers use the standalone `dakm_consumer` Python package. It uses only Python's standard library and has no dependency on DAKM's `app` namespace, the spreadsheet libraries, Git or the network. DWM must explicitly integrate this package and provide a path to the chosen bundle. No DWM code is changed by this release.

## Initialize and verify

Use the source checkouts described in SOURCE-SNAPSHOT.md. If already initialized, verify before rebuilding. `verify-catalog --strict` checks internal catalogue integrity, minimum counts from the inspected source snapshots and the presence of valid-looking Git revision identifiers. It does not establish completeness of the normative requirements, verify Git authenticity or ensure a checkout is clean. An optional rebuild compares the complete regenerated catalogue (including hashes of consumed source files and revisions) with the existing catalogue:

```powershell
py -m app verify-catalog --strict --pronom C:\git\nationalarchives\pronom --dwm C:\git\IKAMR\data-workflow-manager --reference-root C:\git\IKAMR\digital-archive-workflow
```

All three source paths must be supplied together. Use clean, reviewed source checkouts. A later source revision may legitimately have fewer entries; review any baseline gaps rather than silently lowering the baseline. The strict coverage check is not a claim of regulatory completeness. Source licenses must be verified before distributing a generated catalogue.

## Build and use a bundle

In DAKM a9, the Qt action **Bygg kunnskapspakke** builds the entire common profile with strict catalogue verification and an explicit confirmation. The producer version comes from `app/version.py`; the standalone reader still has no dependency on `app`. The low-level standalone `build_bundle` accepts an optional `producer_version` (default `standalone`); the DAKM producer adapter supplies the actual application version. The schema and lookup contract remain unchanged.

```cmd
py -m app build-bundle local\knowledge-common.json --strict
py -m app bundle-lookup local\knowledge-common.json fmt/354 --language NO-BM
py -m app bundle-lookup local\knowledge-common.json M300 --version 5.0 --language NO-NN
```

A depot bundle contains the common approved translations and only the explicitly selected depot's approved translations. It is marked `local-private` and requires explicit consent to export. Keep private bundles outside public repositories. The default `local/` is gitignored, but this does not establish filesystem access control.

```cmd
py -m app --profile ikamr build-bundle local\knowledge-ikamr.json --strict --allow-private
```

The bundle retains the catalogue and source revisions, separate assessment store revisions and canonical SHA-256 digest of the bundle content excluding `bundle_revision`. The digest detects accidental alteration, not malicious re-signing; download trust and signed releases are future work. Bundles are snapshots, not live links. Rebuild and reload explicitly after changes. No draft or retired translation, history file or other depot store is included. An empty assessment store yields a valid catalogue-only bundle. Existing general or version-specific advice is not invented or seeded.

## Python integration

Copy the top-level `dakm_consumer/` folder from the DAKM release into the consuming Python project's import path (do not copy DAKM's `app/`). Use the same version in development and deployment. Load once and reuse the object for many queries. Example:

```python
from dakm_consumer import KnowledgeBase

kb = KnowledgeBase.load(r'C:\knowledge\knowledge-common.json')
result = kb.lookup('fmt/354', language='NO-BM')
metadata = kb.lookup('M300', language='NO-NN', version='noark.5.5.0', fallback=['NO-BM'])
unknown = kb.lookup('UNKNOWN', language='NO-BM')
checks = kb.lookup_many(['arkade5.N5.47', 'kdrs.c01'], version='5.0')
```

Canonical IDs remain supported. Convenience aliases are raw PUIDs (`fmt/...`, `x-fmt/...`), `UNKNOWN`, `Mnnn` and qualified test IDs (`arkade5.N5.47`, `kdrs.c01`, `dwm.control.xpath`). Other identifiers must be explicit. A missing key returns `found: false`; known keys with no assessments return an empty `entries` list. A version mismatch returns `applicable: false`; use the version from the current extraction, not the newest standard. Without a version, selected-version assessments are excluded. For metadata with multiple version definitions, `definition` is null when the version is omitted, but all definitions are available in `reference_data`. General definitions remain available for unversioned references.

Each result records the requested language, applicable standard, selected profile, catalogue revision and bundle revision. Entries include the actual language, fallback flag, profile, assessment and translation revision, comment, recommended action, scope, targets and related references. `suppressed_ids` and `rules` describe depot overrides. Related references are links, not automatic format identification or validation. Render text as text, not executable markup. Do not map these outputs to PASS/FAIL, do not change raw PUIDs, and preserve the original evidence and normative results. Consumers should record the bundle revision in their analysis/report context. Handle missing bundles or unsupported schemas without blocking normative validation; never silently substitute a different depot or language.

## Local approval

Imports remain drafts. Before building a bundle with contributed texts, inspect the draft with `lookup --include-drafts` or export existing values. An authorized local operator can explicitly approve one translation with its current assessment and translation revisions:

```cmd
py -m app approve ASSESSMENT_ID --language NO-NN --assessment-revision 1 --translation-revision 1
```

A new revision and history snapshot are stored; other translations are not approved. Use `--profile ikamr` before `approve` for a depot. This is local CLI approval, not authenticated review, an audit identity or publication. Only trusted operators with filesystem permissions should use it. Review/publishing UI, authentication, remote synchronization, signed bundles and job-level overrides are not implemented. Existing a3 XLSX/ODS files and profile stores retain their schema and remain compatible.
