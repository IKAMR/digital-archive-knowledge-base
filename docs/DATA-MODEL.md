# Data model

Reference keys: `pronom.format.fmt/354`, `noark.5.meta.M300`, `noark.5.5.0.requirement.<source-id>`, `noark.5.valueset.<source-id>`, `test.kdrs.c01`, `test.arkade5.N5.47`. General Noark metadata rows hold version-specific source definitions; source names and constraints are not inferred. Local registry identifiers are preserved even where they are not official requirement numbers. UNKNOWN is an identification status, not a PUID.

Assessment records have a UUID-based stable identity, revision, reference, scope, applicable_versions, language, comment, recommended_action, related_references, merge_mode and review_status. Multiple rows can target one reference. Related references do not imply applicability or equivalence. Additional targets allow one assessment to apply to several same-dataset references; this is distinct from related references. Applicability is stored using fully qualified Noark version identifiers, while workbook flags use short labels. Future typed relationships will extend this schema. The full catalogue revision is a canonical SHA-256 digest. The spreadsheet manifest carries the selected keys, reference digest and store revision. Stale workbooks require re-export. The CLI saves the previous store snapshot before applying edits. Single-writer local alpha; do not share the working store over the network.

## Assessment schema 2 (a2)

The existing catalogue schema is unchanged. Each assessment retains its ID, shared applicability, targets and overall revision. `translations` maps normalized language tags to `comment`, `recommended_action`, `revision`, and `review_status`. The overall status tracks the shared record; translation approval is independent. Changing shared applicability invalidates all translation approvals. Retiring the record disables lookup for all languages. Legacy assessment records retain their IDs and migrate without combining separate records automatically.


## Depot profiles (a3)

See [Depot profiles](DEPOT-PROFILES.md) for profile identity, storage, inheritance, workbook binding and lookup.

## Qt editing (a7)

The GUI uses the existing schema 2 common store and consumer validator. A successful change increments the store revision once; each changed assessment and translation increments once. Shared changes invalidate active translation approvals, while text-only changes preserve other translations. Batch approval validates all requested revisions before writing any of them. Local snapshots are stored under ignored `datasets/history/`. No schema migration, depot changes, automatic publication or normative source edits are required.

## a8 exchange

The internal assessment schema is unchanged. Versioned exchange files use the common registration row contract, per-assessment baselines and explicit import selection; see [Exchange](EXCHANGE.md). Audit receipts are local in ignored `datasets/history/`, not in the consumer bundle.
