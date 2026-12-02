# Grafisk arbeidsflate (a6)

DAKM bruker PySide6 (Qt). Installer og start fra roten av repositoriet:

```powershell
.\install.bat
.\test.bat
.\start.bat
```

Kun en kompatibel ordinær 64-bit Python (3.10 eller nyere) må være forhåndsinstallert; installasjon av pakker krever normalt internettilgang. `install.bat`, `start.bat` og `test.bat` bruker samme Python-velger. Dersom standard-Python er 3.14t (free-threaded), velges en ordinær installasjon i stedet. Den globale Python-konfigurasjonen endres ikke. For CLI, bruk f.eks. `.\start.bat list`, ikke en uspesifisert `py -m app` som kan velge et annet miljø.

Uten argumenter starter `start.bat` Qt-grensesnittet. Ved oppstartsfeil forblir konsollvinduet åpent med feilmeldingen. Med argumenter brukes CLI. `gui.bat` videresender til `start.bat`; gamle `run.bat` kan fjernes.

Arbeidsflaten åpner eksisterende `datasets/catalog.json` og `datasets/assessments.json` for felles profil. Ingen data skrives. Hvis katalogen ikke er initialisert, vises en feilmelding. Etter CLI-import kan du bruke Last på nytt.

Velg datasett, målform, status og eventuelt Noark-versjon. Søk i referansedata og tekster på valgt målform. Kolonner kan sorteres; velg en referanse for å se faglige tekster og kildedata i separate faner. Tekster med flere mål vises under hver relevant referanse, men totalen teller unike vurderinger. Status er språkspesifikk; tilbaketrukne vurderinger vises som tilbaketrukne. Ingen automatisk språkreserve. Noark-versjonsfilteret gjelder referansekatalogen; tekstens virkeområde vises i detaljene.

A6 er skrivebeskyttet. Redigering, lagring og godkjenning kommer i a7; import og eksport av delsett fra GUI kommer i a8. Depotspesifikke profiler er ikke i GUI-omfanget. Eksisterende CLI er uendret bortsett fra ny gui-kommando.
