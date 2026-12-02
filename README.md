# Digital Archive Knowledge Manager (DAKM)

Reference catalogue, Qt editing/approval workspace, subset exchange in XLSX, ODS and JSON, and approved knowledge bundles. Run `.\start.bat --version` for the installed release.

Independent, reusable knowledge base for digital preservation. Official reference data and professional assessments are separate. The software delta does not replace existing local assessments.

## Install and initialize (Windows PowerShell)

See `docs/SOURCE-SNAPSHOT.md` for the inspected commit pins. If needed, clone the official PRONOM repository first: `git clone https://github.com/nationalarchives/pronom.git C:\git\nationalarchives\pronom`.

```powershell
.\install.bat
.\start.bat init-catalog --pronom C:\git\nationalarchives\pronom --dwm C:\git\IKAMR\data-workflow-manager --reference-root C:\git\IKAMR\digital-archive-workflow
.\start.bat list
```

Use the official PRONOM checkout, or specify the exact same revision from `IKAMR/pronom` with `--pronom-origin https://github.com/IKAMR/pronom`. The application records actual file hashes and checkout revisions, including uncommitted source content; ensure clean checkouts before generating a publishable catalogue. DWM should be on dev-0.2.7-alpha. The tool does not fetch or modify the source repositories. Source registry coverage is preserved and may be partial. Metadata identifiers also come from the official XSD files for Noark 5 v3.1, v4.0 and v5.0. Initialize locally before exporting if the catalogue is empty. Software deltas preserve existing catalogue and assessment files.

If initialization fails, repeat the command with `.\start.bat --debug init-catalog ...` (use the same source arguments) to show a full traceback. Optional null PRONOM MIME identifiers are left empty, not invented.

## Export and import

```powershell
.\start.bat export exports\pronom.xlsx --dataset pronom
.\start.bat export exports\metadata.ods --dataset metadata
.\start.bat export exports\tests.ods --dataset tests
.\start.bat export exports\all.xlsx
.\start.bat import exports\metadata.ods
.\start.bat import exports\metadata.ods --apply
.\start.bat export exports\metadata_existing.xlsx --dataset metadata --mode existing
```

Dataset names: pronom, metadata, requirements, valuesets, values, concepts, tests, workflow, policies, identification, review. Use `--reference noark.5.meta.M300` (repeatable) for a selected subset. Use `--data local` before the command to keep a separate private working store; initialize it separately. Blank templates include reference identifiers and available versions, with no professional texts. Edit only scope and subsequent contribution columns. Duplicate a row and clear its assessment ID/revision to add a separate assessment. General scope applies to known applicable versions, or is unversioned when the source gives no version applicability; selected scope requires explicit version flags. Related references are links only, not format determinations. Additional targets allow one assessment to apply to multiple keys of the same dataset. Noark versions are stored as fully qualified IDs (e.g. noark.5.5.0). The References sheet displays source descriptions and details. Imports are preview-only unless `--apply` is supplied; they reject edited reference columns and unknown references. A8 exchanges use assessment-level baselines and explicit conflict review; older workbooks require the original store revision. Existing text cannot be cleared implicitly. Retirement is explicit. Changes remain drafts, never auto-published.

## Tests

Run `test.bat` on Windows to use the same Python selection as the installer and GUI.

ODS dropdown validation, remote publishing, SQLite, CSV, official requirements coverage completion and automatic synchronization are not implemented. Do not commit private job information. Licenses for original code and contributions must be agreed before public redistribution; source material retains original terms.

## Languages (a2)

Default export includes both Bokmal (nb-NO / NO-BM) and Nynorsk (nn-NO / NO-NN), one row per language. Select one or more languages with repeatable `--language` options.

```powershell
.\start.bat export exports\pronom_nn.ods --dataset pronom --language NO-NN
.\start.bat export exports\metadata_both.xlsx --dataset metadata --language NO-BM --language NO-NN --mode existing
```

One assessment ID shares applicability and targets; each translation has its own revision and review status. New rows with identical shared fields and different languages are grouped automatically. To register multiple distinct assessments with identical shared fields in the same language, import them in separate workbooks. Existing rows with the same ID must agree on shared fields; changing shared fields resets existing translations to draft. Retirement applies to the whole assessment. Blank language rows do not create translations or remove text. Import updates only included translations. Schema 1 stores are migrated in memory; the next successful applied change writes schema 2. Re-export a1 spreadsheets before importing. No automatic translation. Approved text lookup supports explicit, labelled fallback via `app.languages.lookup`; report integration is not implemented.

## Depot profiles (a3)

The common store remains `datasets/assessments.json`. Depot profiles are created under the ignored `local/depots/` directory by default. An external directory can be selected with `--depot-root` before the command. No depot data is published automatically.

```cmd
.\start.bat create-profile ikamr --name IKAMR
.\start.bat profiles
.\start.bat --profile ikamr export exports\ikamr.ods --dataset pronom --mode effective
.\start.bat --profile ikamr import exports\ikamr.ods
.\start.bat --profile ikamr import exports\ikamr.ods --apply
.\start.bat --profile ikamr lookup pronom.format.fmt/354 --language NO-NN --include-drafts
```

See [Depot profiles](docs/DEPOT-PROFILES.md) for inheritance, safety and limitations. Re-export a2 sheets before using a3 import. Existing assessment JSON and catalogue do not require migration.

## Consumer bundles (a4)

See [Consumer API](docs/CONSUMER-API.md) for catalogue verification, local translation approval, offline bundles and DWM/SWM integration. The standalone `dakm_consumer` package can be used without installing DAKM or any office libraries. The DWM integration itself is separate.

## Grafisk arbeidsflate (a7)

Installer med `install.bat` og start `start.bat`. Alle BAT-filer bruker samme automatiske valg av ordinær 64-bit Python (minimum 3.10). Free-threaded Python, for eksempel 3.14t, velges ikke. Uten argumenter åpner `start.bat` GUI-et. Med argumenter brukes CLI, for eksempel `start.bat list`, i samme Python-miljø. `gui.bat` er et kompatibilitetsalias; den tidligere `run.bat` kan fjernes. Visning, redigering og godkjenning av felles standardtekster med søk, filter, uavhengige målformer og revisjonshistorikk. Godkjenning er lokal; ingen automatisk publisering. Se [GUI](docs/GUI.md).

## Utveksling av delsett (a8)

Velg **Eksporter delsett** eller **Importer delsett** i GUI-et. Velg datasett, viste/merkede referanser, målformer og status, og format XLSX, ODS eller JSON. `--mode professional` eksporterer bare registrerte fagtekster. For felles CLI-eksport til eksisterende fil kreves `--overwrite`. Import viser forslag og konflikter før eksplisitt lagring. Se [Utveksling](docs/EXCHANGE.md) for format, CLI og samarbeidsregler.

## Referansesøk og kunnskapspakke

Referansesøk (standard) matcher referanse-ID og navn; `fmt` og `x-fmt` avgrenser hver sin PUID-gruppe, og en komplett PUID matcher bare sin egen referanse. Fritekstsøk omfatter også kildedata og fagtekster. PUID-filteret kan kombineres med øvrige filtre. PUID-er sorteres numerisk innen hver gruppe.

Velg **Bygg kunnskapspakke** i GUI-et etter faglig godkjenning. Hele det felles datasettet kontrolleres strengt, uavhengig av aktive filtre, og godkjente oversettelser samles i en JSON-pakke (standard `local/knowledge-common.json`). Ingen utkast, depotspesifikke data eller automatisk publisering. DWM-integrasjon krever DWM a27.

Versjonsnummeret vedlikeholdes i `app/version.py`; GUI, `--version`, pakkens produsentversjon og Python-distribusjon hentes derfra. `manifest.json` er en kompatibilitetskopi som testes mot denne kilden.
