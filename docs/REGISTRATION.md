# Registration workflow

1. Initialize the reference catalogue from clean source checkouts.
2. List datasets and export a selected dataset or selected keys to XLSX or ODS.
3. Open the file in Excel or LibreOffice Calc. Keep the reference columns intact. Fill comments and/or recommendations, choose scope, and optionally add related references or additional targets.
4. Save as XLSX or ODS. Do not convert to CSV, remove the manifest or change the column headers.
5. Preview import. Correct any invalid rows. Use --apply only when satisfied.
6. Re-export a populated workbook for subsequent editing. An old workbook is rejected after any applied changes.

The reference and technical test definitions are not edited by spreadsheet import. Blank new rows are ignored, blank cells cannot delete an existing value, and retirement requires an explicit action. Drafts are local and not automatically approved or published. XLSX has dropdown validations; ODS uses the same textual values and import checks but does not yet include native dropdowns. The initial alpha is CLI-only; no GUI or concurrent editing support yet.
