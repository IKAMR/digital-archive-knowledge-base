## v0.1.0-a9

- Authoritative application version in `app/version.py`, CLI `--version`, dynamic distribution metadata, GUI title and bundle producer version. Manifest mirror verified by regression test.
- Separate reference/name search and full-text search, exact PUID namespaces, numeric PUID sorting and independent fmt/x-fmt filter.
- Build a strict, approved-only common knowledge bundle directly in Qt, with preview counts, explicit overwrite confirmation, stale-session and destination protection. Reuse bundle service from CLI.
- Existing catalogue, assessments, schema-1 consumer contract, spreadsheet exchange, depot CLI and launchers preserved. DWM integration is separate.

## v0.1.0-a8

- GUI subset exchange in native XLSX, ODS and versioned JSON with reference selection, dataset, language, status and professional-only export.
- Preview and select assessment groups, compare current/incoming content, explicitly resolve eligible conflicts or skip, preserve omitted translations and unrelated records.
- Per-assessment baselines allow unrelated edits between export and import; catalogue and profile identity remain strict; legacy DAKM workbooks retain whole-store checks.
- Common-profile CLI supports JSON, professional-only export, status filters, explicit overwrite and selective import. Imported content is draft; local audit receipts and revision history retained.
- Existing consumer bundle contract, catalogue, assessment data, depot CLI and Windows launchers preserved. External spreadsheets without a DAKM manifest require mapping before import.

## v0.1.0-a7

- Create and edit common assessments directly in Qt, including independent Bokmal/Nynorsk text tabs, version applicability, shared targets and related references.
- Save validated drafts with stable identities, revision checks, local history and unsaved-change protection.
- Approve individual translations or explicitly reviewed batches of unique visible texts; retain independent approval status and approved-only bundles.
- Improve reference sorting, column widths and editing actions; preserve CLI, launchers, catalogue, assessments and depot stores.
- GUI spreadsheet subset operations remain scheduled for a8.

## v0.1.0-a6

- `start.bat` launches the Qt browser by default, retains CLI arguments, and keeps the console open on GUI failure; replaces `run.bat`.

- Shared Windows Python selection for install, GUI, CLI and tests; skip free-threaded interpreters and install dependencies in the selected regular 64-bit Python environment.

- Optional PySide6 common knowledge browser with dataset, language, status and Noark version filters, search and sortable columns.
- Read-only reference and assessment details, shared-target indexing and reload.
- CLI and existing data retained; editing and approval deferred to a7.

## v0.1.0-a5

- Accept null, missing and blank optional PRONOM identifier text without inventing MIME values.
- Reject malformed identifier data with source path and index; preserve PUID mismatch checks.
- Add CLI --debug for full tracebacks.
- Regression tests for real-world nullable identifier shapes.

## v0.1.0-a4

- Catalogue integrity and baseline coverage verification; optional source rebuild comparison.
- Versioned offline knowledge bundles for common and individual depot profiles, approved translations only.
- Standalone standard-library consumer API with indexed lookup, source and revision information.
- Explicit local translation approval with revision checks and history.
- Faster XLSX row construction for full-catalogue registration.

## v0.1.0-a3

- Independent local depot stores and profile-bound XLSX/ODS exports and imports.
- Advisory lookup with append, replace, inherit and suppress; language and version applicability preserved.
- Common reference sheet and conflict checks for effective exports.
- Existing catalogue and common assessments retained.

# Changelog

## v0.1.0-a2

- Shared multilingual assessment records; Bokmal and Nynorsk aliases and repeatable language selection.
- XLSX/ODS multilingual round-trip, independent translation revisions, explicit fallback, schema 1 migration.
- Preserve local catalogue and assessment store in delta distribution.

# Changelog

## v0.1.0-a1
- Independent Python reference catalogue builder for PRONOM and Noark/DWM source checkouts.
- Empty professional assessment store and common reference namespaces.
- Native XLSX and ODS export/import, selection, common and version-specific applicability, shared assessments and reference links.
- Import preview, explicit apply, draft status, retirement, revision history and stale workbook rejection.
- Initial automated round-trip tests.
