# Utveksling av delsett (a8)

Arbeidet gjelder felles kunnskapsbase (`profile.common`). XLSX, ODS og JSON har samme registreringsmodell, stabile referanse-ID-er og målformer. JSON-utveksling er et eget versjonert format, ikke `datasets/assessments.json` og ikke DWM/SWM-kunnskapspakken. Ingen depotprofil, automatisk publisering eller direkte nettverkssynkronisering.

## Eksporter fra GUI

1. Velg datasett og søk/filter i hovedvinduet. Merk eventuelt flere referanser med Ctrl/Shift.
2. Velg **Eksporter delsett**. Velg viste, merkede eller alle referanser, eventuelt et bestemt datasett.
3. Velg innhold: **Kun registrerte fagtekster** (`professional`), referanser med og uten tekster (`existing`) eller tom registreringsmal (`empty`). Velg målformer og tekststatus. Telleren viser antall rader og unike vurderinger. Tekster med flere mål eksporteres én gang per målform, med alle tilhørende mål-ID-er. Tilbaketrukne tekster eksporteres ikke.
4. Velg XLSX, ODS eller JSON. Oppgi eventuelt kort bidragsyter/kilde (for eksempel institusjon, ingen personnavn eller uttrekksopplysninger). Bekreft filnavn og eventuell overskriving.

**Viste referanser** bruker hovedvinduets søk og filtre, inkludert referansens Noark-versjon. Dialogens målform/status filtrerer deretter de konkrete tekstene; det er ikke et filter på vurderingens virkeområde. Velg alle referanser for å gjøre et utvalg uavhengig av hovedvinduets filtre.

## Importer fra GUI

1. Velg **Importer delsett** og åpne en DAKM-utvekslingsfil. Filen kontrolleres før en eneste endring gjøres.
2. Se antall nye, endrede, uendrede, konflikter og eventuelle tilbaketrekkinger. Velg en rad for å sammenligne eksisterende vurdering med innkommende felter og resultatet av en eventuell import.
3. Merk bare vurderingene du vil ta inn. Nye og endrede er forhåndsmerket; uendrede, konflikter og tilbaketrekkinger er ikke. Utvalget gjøres per vurdering (alle inkluderte målformer for samme ID).
4. **Importer valgte** krever eksplisitt bekreftelse. Nye og endrede målformer får status utkast og lokal revisjon. Målformer som ikke er inkludert beholdes, men endring av felles virkeområde/lenker krever ny godkjenning av aktive målformer. Godkjenn separat etter faglig gjennomgang.

Import av en identisk vurdering er en no-op. Ulike ID-er med identiske tekster dupliseres ikke; delvise duplikater med ulik ID blokkeres og må håndteres ved å redigere den eksisterende vurderingen. Et utelatt delsett slettes aldri. Tomme rader og tomme enkeltfelt sletter ikke eksisterende tekst; fjerning av felt gjøres eksplisitt i redigeringsdialogen. Tilbaketrekking er en eksplisitt handling (`retire`) i registreringsformatet og gjelder hele vurderingen. Import kan ikke gjenopplive en tilbaketrukket vurdering eller målform.

### Revisjoner og konflikter

- Utvekslingsformatet har katalogrevisjon, profil, eksporterte referanser, språk og en digest/revisjon for hver eksportert vurdering. Alle formater bruker samme kontroll.
- Katalogrevisjonen må være identisk. Bruk samme kilderevisjoner og identisk katalog. Ingen automatisk mapping mellom ulike katalogversjoner.
- Nye a8-filer tåler endringer i andre vurderinger. En eksisterende vurdering som avviker fra kildens baseline og vil bli endret, vises som konflikt. Dette gjelder også en fagtekst som er endret på en annen installasjon. Uendrede tekster er uendrede selv ved ulike revisjonsnummer.
- Konflikter med samme aktive ID kan løses ved eksplisitt valg av innkommende felt etter sammenligning. Lokale endringer som ikke er med i importen beholdes, med unntak av felles virkeområde og dermed godkjenningsstatus. En tilbaketrekking fra foreldet revisjon eller en tilbaketrukket lokal tekst kan ikke overstyres her.
- En ID som ikke finnes lokalt kan importeres fra en a8-utvekslingsfil. ID-en beholdes; godkjenningsstatus og revisjonstall fra kilden blir ikke lokale godkjenninger.
- Før faktisk lagring kontrolleres hele den lokale katalogen og vurderingsregisteret på nytt. Endring etter forhåndsvisning medfører avvisning. Valgte vurderinger lagres i én ny registerrevisjon. Dette er fortsatt en lokal single-writer-løsning, ikke en database med samtidige skrivere.
- Eldre DAKM-regneark (a3–a7) kan importeres når opprinnelig katalog/profil og hele registerrevisjonen fortsatt stemmer. Eksporter dem på nytt med a8 for den nye delsettkontrollen.
- Import lagrer et lokalt kvitteringsdokument i Git-ignorerte `datasets/history/` med kilde/bidragsyter, pakke-digest, kilde-ID, lokal ID, kilde- og lokal revisjon og registerdigest før/etter. Kvitteringen skrives før registeret og slettes ved fanget lagringsfeil; ved et prosesskrasj må etter-digest samsvare med registeret eller historikken for å bekrefte import. Kildeetiketter er selvoppgitte, ikke autentiserte eller signerte. De er ikke en del av DWM-pakken.

## CLI

```powershell
.\start.bat export exports\professional.json --mode professional --contributor IKAMR
.\start.bat export exports\pronom.xlsx --dataset pronom --mode professional --language NO-BM --status draft
.\start.bat export exports\metadata.ods --dataset metadata --mode existing
.\start.bat export exports\selection.json --mode professional --reference pronom.format.fmt/354 --reference noark.5.meta.M300
.\start.bat import exports\professional.json
.\start.bat import exports\professional.json --apply
```

`--overwrite` kreves ved eksisterende målfil i felles profil. `--select` kan gjentas med nøklene vist i forhåndsvisningen (vurderings-ID eller `new:...`). `--accept-conflict` krever eksplisitt `--select` for samme nøkkel. CLI avviser en uavgrenset `--apply` hvis filen har konflikter; velg sikre poster eller bruk GUI. For gamle depotprofiler er tidligere CLI beholdt, de nye funksjonene gjelder kun felles profil.

## JSON-kontrakt

`kind: dakm.assessment-exchange`, `exchange_schema_version: 1`, `manifest` (samme strengverdier som regnearkets `_manifest`) og `rows` (ett objekt per registreringsrad, feltnavn fra `core.FIELDS`). Se `schemas/exchange.schema.json`. Kun eksporterte referanser/målformer og deres fagtekster er med; baseline-digester inneholder ikke tekst for andre målformer. Ingen automatisk godkjenning eller sletting. Ikke rediger interne JSON-filer manuelt.

Et fremmed regneark uten DAKM-manifest og ID-kolonner er ikke en gyldig utvekslingsfil. Import av IKARs opprinnelige regneark må mappes til DAKM-registreringer etter inspeksjon av det faktiske arket; a8 er ikke en generell Excel/ODS-kolonnekonverterer.
