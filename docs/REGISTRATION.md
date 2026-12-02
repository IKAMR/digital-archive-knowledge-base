# Registration workflow

1. Initialize the reference catalogue from clean source checkouts.
2. List datasets and export a selected dataset or selected keys to XLSX or ODS.
3. Open the file in Excel or LibreOffice Calc. Keep the reference columns intact. Fill comments and/or recommendations, choose scope, and optionally add related references or additional targets.
4. Save as XLSX or ODS. Do not convert to CSV, remove the manifest or change the column headers.
5. Preview import. Correct any invalid rows. Use --apply only when satisfied.
6. Re-export a populated workbook for subsequent editing. Legacy workbooks are rejected after applied changes. A8 exchanges use assessment-level baselines and a conflict preview.

The reference and technical test definitions are not edited by spreadsheet import. Blank new rows are ignored, blank cells cannot delete an existing value, and retirement requires an explicit action. Drafts are local and not automatically approved or published. XLSX has dropdown validations; ODS uses the same textual values and import checks but does not yet include native dropdowns. GUI editing and exchange are supported in a8; concurrent writers are not supported.

## a2 languages

Select language(s) at export using `--language NO-BM` or `--language NO-NN` (repeatable). Default: both. The spreadsheet uses one row per language, not separate worksheets. For a new multilingual assessment keep shared fields identical across language rows. For an existing assessment keep its ID and revision. Import preview precedes apply. Re-export after any applied update; older exports are rejected.


## Depot profiles (a3)

See [Depot profiles](DEPOT-PROFILES.md) for profile identity, storage, inheritance, workbook binding and lookup.

## a8 exchange

See [Exchange](EXCHANGE.md) for JSON, professional-only export, filters, selective imports, conflict handling and compatibility with older DAKM worksheets.
