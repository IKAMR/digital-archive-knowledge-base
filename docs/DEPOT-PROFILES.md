# Depot profiles (a3)

## Storage and lifecycle

The common assessments remain in `datasets/assessments.json`, with existing schema 2 translations. Each explicitly created depot stores `profile.json`, `assessments.json` and `history/` under `local/depots/<id>/`. `--depot-root` can point to an external directory; `--profile` selects a single depot or `common`. Both are global options (before the command). Profile IDs are stable lowercase slugs and are normalized to `profile.depot.<id>`. No public depot directories are seeded. Do not store private information in a public repository; `.gitignore` is not an access control system. External directories require appropriate filesystem permissions and backups.

## Spreadsheet maintenance

`--mode empty` gives empty registration rows; `--mode own` (alias `existing`) includes the selected profile's own values and blank rows for uncovered references. `--mode effective` adds an `Inherited` sheet containing common texts (including draft status); it never copies them into editable records. The `Inherited` sheet is informational and is ignored on import. XLSX protects that sheet against ordinary editing; ODS does not. Choose XLSX or ODS via filename. Language and applicability selectors are unchanged. Import binds to the exported profile, reference revision and profile store digest; effective exports also bind to the common store digest. A2 workbooks must be re-exported. Changes are local drafts only.

## Advisory lookup

`lookup <reference> --language NO-BM --version 5.0` resolves one reference and optional Noark version. Without a version, only scope `all` applies. Approved translations are used by default; `--include-drafts` permits preview, and `--fallback NO-NN` explicitly permits fallback. Each result carries source profile, ID, language, fallback and merge mode. No normative validation or original evidence is changed.

| merge_mode | Meaning |
|---|---|
| append | Add depot advice to common advice |
| replace | Hide matching common advice and return depot advice |
| inherit | Keep common advice; no additional text returned for this rule |
| suppress | Hide matching common advice without additional text |

Rules match the queried reference (including shared targets), version and selected language or explicit fallback. Replacement and suppression operate at the assessment collection level for that query, not individual text fields. If multiple rules match, any approved replacement/suppression hides common entries; all matching append/replace depot entries remain visible. Inherit is a no-op relative to other active rules. Retirement removes a rule from lookup. Blank text is permitted for inherit/suppress; use retire to remove a rule. Approval workflow is not implemented in this alpha: import always creates drafts. Do not hand-edit approved statuses in production. The lookup API is a foundation for the later review/publishing tools.

## Limitations

One common parent per depot, not arbitrary profile inheritance. No field-level override or job-level profile yet. No private Git synchronization, GUI, access-control management, concurrent writer locking or automated approval. Keep a single writer per local store. Test fixtures exercise XLSX/ODS round-trip; desktop office applications and full source catalogues are not tested here.
