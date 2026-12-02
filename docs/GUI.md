# Grafisk arbeidsflate (a9)

DAKM bruker PySide6 (Qt). Installer og start fra roten av repositoriet:

```powershell
.\install.bat
.\test.bat
.\start.bat
```

Kun en kompatibel ordinær 64-bit Python (3.10 eller nyere) må være forhåndsinstallert; installasjon av pakker krever normalt internettilgang. `install.bat`, `start.bat` og `test.bat` bruker samme Python-velger. Dersom standard-Python er 3.14t (free-threaded), velges en ordinær installasjon i stedet. Den globale Python-konfigurasjonen endres ikke. For CLI, bruk f.eks. `.\start.bat list`, ikke en uspesifisert `py -m app` som kan velge et annet miljø.

Uten argumenter starter `start.bat` Qt-grensesnittet. Ved oppstartsfeil forblir konsollvinduet åpent med feilmeldingen. Med argumenter brukes CLI. `gui.bat` videresender til `start.bat`; gamle `run.bat` kan fjernes.

Arbeidsflaten åpner eksisterende `datasets/catalog.json` og `datasets/assessments.json` for felles profil. Katalogen er skrivebeskyttet; bare eksplisitt lagring, import og godkjenning endrer vurderingsfilen. Hvis katalogen ikke er initialisert, vises en feilmelding. Etter CLI-import kan du bruke Last på nytt.

Velg datasett, målform, status og eventuelt Noark-versjon. Velg Referansesøk (standard) for ID og navn, eller Fritekstsøk for alt referanseinnhold og tekster på valgt målform. `fmt`/`x-fmt` i referansesøk matcher bare egen gruppe, full PUID er eksakt. PUID-filteret avgrenser gruppe også ved fritekstsøk. PUID-er sorteres numerisk innen gruppen. Kolonner kan sorteres; velg en referanse for å se faglige tekster og kildedata i separate faner. Tekster med flere mål vises under hver relevant referanse, men totalen teller unike vurderinger. Status er språkspesifikk; tilbaketrukne vurderinger vises som tilbaketrukne. Ingen automatisk språkreserve. Noark-versjonsfilteret gjelder referansekatalogen; tekstens virkeområde vises i detaljene.

## Rediger og lagre

1. Velg en referanse i tabellen. Velg **Ny** for en selvstendig standardtekst eller velg en eksisterende tekst i nedtrekkslisten og trykk **Rediger**. Dersom teksten gjelder flere referanser, redigeres den samme felles vurderingen fra alle mål.
2. Fyll ut faglig vurdering og/eller anbefalt tiltak på fanen Bokmål eller Nynorsk. En tom ny målform oppretter ingen oversettelse. Du kan bytte mellom fanene før lagring. Eksisterende tekst kan ikke tømmes helt; tilbaketrekking gjøres eksplisitt via eksisterende CLI/regnearkfunksjon.
3. Virkeområde gjelder alle målformer. Velg alle relevante versjoner eller konkrete Noark-versjoner. Andre mål må være fullstendige referanse-ID-er i samme datasett; relaterte referanser er bare henvisninger. Skill ID-er med semikolon. Valideringen avviser ukjente referanser og ugyldige versjonskombinasjoner.
4. **Lagre som utkast** skriver `datasets/assessments.json` med ny revisjon dersom noe er endret. Ren tekstendring påvirker kun valgt målform. Endring av felles virkeområde/lenker krever ny godkjenning av alle aktive målformer. Avbryt eller lukk dialogen for å forkaste ulagrede endringer etter bekreftelse. Vurderings-ID beholdes. Ingen automatisk oversettelse eller godkjenning.

## Godkjenn tekster

- **Godkjenn tekst** godkjenner den valgte vurderingen på valgt målform, ikke alle språk.
- **Godkjenn viste tekster (n)** samler aktive utkast/gjennomgåtte tekster fra referansene i den filtrerte tabellen på valgt målform. Bruk gjerne status Utkast. En tekst med flere mål telles én gang. Noark-versjonsfilteret avgrenser referanser, ikke virkeområdet til hver enkelt tekst; sjekk virkeområdet i forhåndsvisningen.
- Begge handlinger viser de konkrete tekstene, målform, virkeområde og revisjoner. Kryss av for gjennomgang før godkjenning. Godkjenning lagres lokalt i én transaksjon; godkjente oversettelser blir tilgjengelige i neste kunnskapspakke. Den andre målformen endres ikke.
- **Historikk** viser gjeldende vurdering og tidligere lokale revisjoner fra `datasets/history/`. Historikk er skrivebeskyttet; ingen gjenoppretting i a7.

Etter lagring eller godkjenning oppdateres tabell og filterstatus. Ved endringer på disk etter innlasting avviser GUI lagring/godkjenning: bruk Last på nytt. Dette er fortsatt en lokal enkeltbruker-/single-writer-løsning, ikke en flerbrukerdatabase. Historikk lagres før endring; samme JSON-modell som CLI og regneark. A8-utveksling kontrollerer den enkelte vurdering; eldre regneark må eksporteres på nytt etter registerendringer. Ingen automatisk Git-commit, publisering eller kunnskapspakkebygging.

Når fagtekstene er godkjent, velg **Bygg kunnskapspakke**. Velg fil (standard `local/knowledge-common.json`), kontroller antall referanser, unike godkjente vurderinger og målformer, og bekreft. Hele felles datasett brukes uavhengig av tabellfiltre. Streng katalogkontroll er obligatorisk; utkast og tilbaketrukne tekster utelates. En pakke uten godkjente tekster gir kun referansedata. Eksisterende pakke kan bare erstattes etter bekreftelse og dersom den tilhører samme profil. Utdatert GUI-snapshot avvises.

Alternativ CLI:

```powershell
.\start.bat build-bundle local\knowledge-common.json --strict
```

## Utveksling av delsett

Bruk **Eksporter delsett** / **Importer delsett** i hovedvinduet. Merk flere referanser med Ctrl/Shift eller bruk søk og filter for å velge viste referanser. A8 støtter XLSX, ODS og JSON med målform-/statusfilter, forhåndsvisning, sammenligning og selektiv import. Se [Utveksling](EXCHANGE.md). Depotspesifikke profiler er ikke i GUI-omfanget. Eksisterende CLI er beholdt.
