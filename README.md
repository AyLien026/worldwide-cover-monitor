# Worldwide Covers Monitor · Version 1.2

**Ein kleiner, unabhängiger Beobachtungsdienst für philatelistische Meldungen.**

Er prüft öffentliche Quellen, filtert thematisch passende Einträge, erkennt bereits bekannte Links, führt ein durchsuchbares HTML-Archiv und kann neue Funde optional per Zulip-Bot melden. Ein Betrieb **ohne eigenen Server** ist via GitHub Actions + GitHub Pages möglich.

## Sofort ansehen

Die Datei `index.html` im Browser öffnen. Das Archiv funktioniert auch offline. Zu Beginn ist die Liste bewusst leer: Es werden **keine erfundenen oder als aktuell ausgegebenen Testmeldungen** angezeigt. Der Quellenabruf füllt die Liste.

## Für automatische Aktualisierungen: GitHub

1. Ein neues GitHub-Repository erstellen, z. B. `worldwide-covers-monitor` (am einfachsten öffentlich, ohne private Daten).
2. **Den entpackten Inhalt dieses ZIP-Archivs** hochladen, sodass `.github/workflows/monitor.yml`, `monitor.py` und `index.html` im Stammverzeichnis liegen, **nicht** in einem zusätzlichen Unterordner. Versteckte Ordner wie `.github` müssen mit übertragen werden (Finder am Mac: `⌘` + `⇧` + `.` zeigt versteckte Dateien an). Das ZIP **nicht als einzelne Datei** hochladen.
3. Unter **Settings → Pages → Build and deployment → Source** unbedingt **GitHub Actions** auswählen (nicht `Deploy from a branch`, denn von Workflows mit `GITHUB_TOKEN` gepushte Commits starten keinen GitHub-Pages-Build).
4. In GitHub unter **Actions** den Workflow „Worldwide Covers Monitor“ mit **Run workflow** einmal manuell starten. Der erste Lauf baut den Datenbestand auf, lädt die aktualisierten JSON/JS-Daten hoch und veröffentlicht anschließend die HTML-Seite. Prüfen, ob beide Jobs `monitor` und `deploy` grün sind.
5. Danach prüft GitHub Actions die Quellen täglich gegen 08:37 Uhr (Europe/Berlin), sofern der Workflow aktiv bleibt. GitHub garantiert nicht die exakte Startminute. In öffentlichen Repositories können geplante Workflows nach 60 Tagen ohne Repository-Aktivität automatisch deaktiviert werden.

**Wichtig:** Ein GitHub-Account ist hier noch nicht verbunden. Die ZIP-Datei ist bereit, aber ich habe keine Dateien in dein GitHub-Konto hochgeladen und keine öffentliche Website veröffentlicht. Auch ist im Erstellungscontainer keine Verbindung zu den Live-Feeds möglich; der reale Erstabruf muss in GitHub oder auf einem verbundenen Rechner erfolgen.

## Optional: Auf eigenem Rechner

Python **3.9 oder neuer** verwenden und im entpackten Ordner `python3 monitor.py` ausführen. Es werden ausschließlich Python-Standardbibliotheken benutzt. Das Archiv kann man danach lokal öffnen. Für ältere macOS-Versionen ist Python 3 ggf. gesondert nötig. Der automatische Hintergrundbetrieb über GitHub ist meist einfacher.

Ein reiner Parser-Test ohne Internet geht mit `python3 -m unittest discover -s tests -v` (aktuell acht Tests). Die mitgelieferte `fixtures/rss.xml` enthält ausschließlich als Demo markierte Beispiele. Bei Quellenfehlern bricht der Monitor nicht vollständig ab, sondern protokolliert sie in `data/state.json`.

## Internationale Postverwaltungen und offizielle Bulletins

**Version 1.2** enthält acht aktivierte offizielle Informationsquellen mit eigenen Adaptern:

| Postverwaltung | Veröffentlichung | Was der technische Monitor erkennt |
|---|---|---|
| Deutsche Post | Stempel und Informationen | neue Ausgabennummer auf der Übersichtsseite |
| USPS, USA | Postal Bulletin | neue fortlaufende Ausgaben anhand der PDF-URLs; *Pictorial Postmarks* sind darin enthalten, werden aber nicht einzeln extrahiert |
| Royal Mail, UK | Postmark Bulletin | verlinktes aktuelles PDF und Änderungen desselben PDFs per Prüfsumme |
| Schweizer Post | PhilaNews | neue Monats-PDFs mit Sonder- und Letzttagsstempeln |
| Schweizer Post | Die Lupe | das jeweils neueste Heft nach Jahr und Ausgabennummer |
| Österreichische Post | Sonderpostämter | aktuelle Jahres-PDF und inhaltliche Aktualisierungen |
| Österreichische Post | Philatelietage | aktuelle Jahres-PDF und inhaltliche Aktualisierungen |
| Australia Post | Stamp Bulletin | neue Ausgaben anhand verlinkter PDFs |

Zusätzlich bleiben die vorhandenen allgemeinen RSS-Quellen aktiviert. Mehrere weitere **offizielle Referenzquellen** sind in `sources.json` samt Original-URL verzeichnet, werden aber **noch nicht automatisch in das Webarchiv eingelesen**: Åland Post (Orts- und Motivstempel einschließlich Märket), Canada Post (Details / Stamp Catalogue), NZ Post Collectables (Ross Dependency), An Post (Irland), PostNord Schweden. Diese Unterscheidung ist bewusst: Eine offizielle Webseite ist nicht automatisch ein zuverlässig auswertbarer Feed.

**Ablauf:** Eine neue Ausgabe wird als Link zum offiziellen Dokument erfasst. Die einzelnen Stempeldaten, Fristen und Einsendeanschriften müssen bislang **im Original** geprüft werden, besonders bei PDFs. Für Royal Mail und die beiden österreichischen Jahres-PDFs prüft der Monitor außerdem einen PDF-Inhaltshash, damit geänderte Stempelübersichten unter gleichbleibender URL nicht übersehen werden. Das kostet zusätzliche Abrufe (jeweils bis max. 25 MB).

**Bitte beachten:** Die neuen offiziellen Quellen sind anhand der offiziellen Webseiten recherchiert und Parser-Funktionen wurden mit lokalen Testbeispielen geprüft. Ein echter Live-Test sämtlicher Quellseiten über Python konnte in der Erstellungsumgebung nicht ausgeführt werden. Änderungen an Seitenstrukturen, Anti-Bot-Schutz oder blockierte PDF-Abrufe können Fehler erzeugen; prüfe den ersten GitHub-Actions-Lauf unter `data/state.json`. Der USPS-Nummernbereich in `sources.json` ist für Ende 2026 vorkonfiguriert und muss für Folgejahre angepasst werden. Alle Referenzquellen können auch ohne Monitor einzeln über die Oberfläche geöffnet werden.

Die Nachrichten werden nach Schlagwörtern gefiltert, außer bei offiziellen Heften, die als Gesamtausgabe erfasst werden. Diese Methode kann Meldungen übersehen oder unpassende aufnehmen. Quelleninhalte werden nicht vollständig gespiegelt. Als zusätzliche Obergrenze gelten 400 Fundstücke.

## Philatelic news und Archivdauer

Die Zusatzquellen [Åland Post](https://alandstamps.com/en/blogs/nyheter-och-artiklar), [Posti](https://www.posti.fi/en/latest-news-at-posti/articles) und [SingPost](https://www.singpost.com/corporate/media-centre) liefern datierte Artikel zu Briefmarken, Ausgabeprogrammen, Sonderstempeln und verwandten Sammelthemen. Die Auswahl erfolgt nach Überschriften. Pro Abruf kommt je Quelle die jüngste passende Meldung infrage. Zusammen erhalten die in `sources.json` mit `selected_news` markierten Quellen höchstens drei neue Einträge in sieben aufeinanderfolgenden Tagen. Die übrigen Quellen und die PDF-Auswertung haben ein eigenes Verfahren.

Beim täglichen Lauf entfallen Einträge, deren Aufnahme in den Monitor länger als 40 Kalendertage zurückliegt. Grundlage ist `first_seen` in UTC. Bei der Aufnahme datierter Nachrichten prüft der Monitor zusätzlich, ob die Veröffentlichung höchstens 40 Tage zurückliegt. Ein im Text genannter Stempeltermin oder Ausgabetag bestimmt die Archivdauer nicht.

- `data/items.json` und `data/items.js` enthalten denselben aktuellen Bestand. Frühere Versionen bleiben in der Git-Historie.
- `data/retired_ids.json` enthält nur Kennungen. Diese Liste verhindert, dass unveränderte Links und PDF-Treffer wieder als neu erscheinen. Sie wird nicht auf GitHub Pages ausgeliefert.
- Unter **Saved** bleiben markierte Einträge im lokalen Browserspeicher verfügbar. Ältere Sternchen erhalten beim nächsten Aufruf eine Kopie, sofern der Eintrag dann noch im Archiv ist. Beim Löschen der Websitedaten gehen auch die lokal gespeicherten Kopien verloren.

## Optional: Zulip-Bot

Der Monitor funktioniert **ohne** Zulip. Wenn du Nachrichten zusätzlich in einen Zulip-Kanal schicken möchtest:

1. Einen Zulip-Bot mit API-Key erstellen und einen Kanal für die Meldungen vorbereiten.
2. In GitHub unter Repository → **Settings → Secrets and variables → Actions** diese Secrets anlegen:
   `ZULIP_SITE` (z. B. `https://beispiel.zulipchat.com`), `ZULIP_BOT_EMAIL`, `ZULIP_API_KEY`, `ZULIP_CHANNEL` (Name des Kanals).
3. Bei neuen Meldungen verschickt die Integration die Original-Links und Überschriften; der erste Bestandslauf soll keine Nachrichtenflut auslösen. Der Bot benötigt Schreibrechte für den Kanal.

**Sicherheit:** Niemals API-Schlüssel in `sources.json` oder andere Dateien schreiben. GitHub Pages veröffentlicht die Archivdaten; keine Privatanschriften, nicht öffentlichen Kontakte oder persönliche Nachrichten darin ablegen.

## Was Version 1 noch nicht kann

- Keine automatisierte Überprüfung, ob eine reale Poststelle Sammlerpost annimmt.
- Keine KI-Klassifikation oder semantische Dublettenprüfung. Gleichartige Meldungen mit verschiedenen Links können mehrfach auftauchen.
- Kein gemeinschaftliches Online-Bearbeiten von Einträgen. *Vorgemerkt* und *Gelesen* werden ausschließlich lokal im jeweiligen Browser gespeichert.
- Kein automatisches Extrahieren der Stempeltermine aus PDF-Heften.
- Keine garantierte Verfügbarkeit aller Feeds: Bei geänderten Quellformaten muss die Konfiguration angepasst werden.

## Technisches Konzept

`Offizielle Bulletins (HTML/PDF-Link) oder RSS → Parser → URL-/PDF-Hash zur Dublettenprüfung → JSON-Archiv → HTML-Oberfläche → optional Zulip-API`.

Das Quellenarchiv ist das technische Projekt; die zusätzlich in ChatGPT eingerichtete tägliche Recherche läuft unabhängig davon und speist dieses JSON-Archiv **nicht automatisch**.


## Country Explorer (public postage reference + collecting links)

The main Pages deployment now includes three connected public views:

- **Country Explorer:** `https://aylien026.github.io/worldwide-cover-monitor/countries/` — search countries and postal territories, inspect source-reviewed and unverified postal rates, see destination zones and announced changes, open official postal tariff sources, and search the public Worldwide Covers blog for related covers.
- **Postage Rates:** `https://aylien026.github.io/worldwide-cover-monitor/postage/` — detailed international postage directory.
- **Philatelic Bulletin Monitor:** `https://aylien026.github.io/worldwide-cover-monitor/` — publicly sourced philatelic bulletin archive.

The Explorer reads the **same** `postage/rates.json` as the postage directory. It does not maintain a second copy of tariffs. The deployment workflow copies `countries/index.html` to GitHub Pages and includes `countries/**` in its push triggers. The optional "Related monitor entries" section reads `data/items.json`, but only shows entries associated with the country of the publishing source; a bulletin link does **not** prove a collector can request a specific postmark.

**Visible data policy:** Unpriced research records remain in `postage/rates.json`, but are excluded from both public country lists. A numeric tariff can still be marked *Unverified*; neither a detected number nor a previously source-reviewed tariff should be treated as an unquestionable current counter price. There is no public listing of confidential addresses or private philatelic working-group information.

### Blogger embedding

A Blogger page can embed the Explorer using the HTML view:

```html
<div style="width:100%;max-width:1200px;margin:0 auto;">
  <iframe
    src="https://aylien026.github.io/worldwide-cover-monitor/countries/"
    title="Worldwide Covers Country Explorer"
    style="display:block;width:100%;min-height:1100px;border:0;background:#fff;"
    loading="lazy"
    referrerpolicy="strict-origin-when-cross-origin">
  </iframe>
</div>
```

The Explorer automatically hides its introductory hero when embedded in an iframe to avoid duplicating the host Blogger page heading. Blogger does not automatically create a navigation/menu entry: it must be added in the blog's **Pages / Layout** controls. The iframe has a fixed minimum height because Blogger and GitHub Pages are different origins and cannot safely auto-resize one another without an additional integration.

Direct URL to a country: `/countries/?country=Japan` (country names in query parameters are URL-encoded). The blog cover link opens a **search** on Worldwide Covers; it does not assert a matching existing article. Official source links can change over time.


## Polar Philately Atlas — experimental replacement for the Blogger polar page

Prototype URL: https://aylien026.github.io/worldwide-cover-monitor/polar/

This page is **a preview**, not a direct replacement of https://www.worldwidecovers.com/p/polarphilately.html. Nothing in Blogger is modified automatically.

### Contents

- Interactive, dependency-free polar stereographic projections for Antarctica, the Arctic and the subantarctic islands, with approximate Natural Earth country outlines.
- 58 curated research and philatelic sites in `polar/stations.json`; approximate and dated coordinates, activity, operator, official station/postal sources and documented postal-history evidence where available.
- Site search, operating-pattern and national operator filters; a source-documented postal-information filter; TAAF and AAT shortcuts. A territory shortcut operates within the selected geographic region.
- Official site links plus public Worldwide Covers **search links**. The presence of a link is not evidence that a cover from that station exists or that a postal service accepts private collectors' mail.
- Automatic, batched temperature lookup from Open-Meteo, **explicitly labelled a numerical weather-model estimate, not an on-site live measurement**. Browser/network limitations can prevent readings; a station's official meteorological observations are preferable when available.
- `polar/land.json` contains a simplified, attributed subset of Natural Earth geographic outlines sourced from `johan/world.geo.json`. These are approximations, not navigational boundaries.

Update individual stations in `polar/stations.json` only. GitHub Actions deploys `polar/**` changes automatically (alongside the regular postage and bulletin site). The map requires no commercial mapping key or API token.

### Blogger: embedding the prototype

Create or edit the Blogger page in its HTML editor and insert the iframe below in place of the existing maps after testing. The iframe will show its own station filters but hide its introductory hero in embedded mode:

```html
<div style="width:100%;max-width:1200px;margin:0 auto">
  <iframe src="https://aylien026.github.io/worldwide-cover-monitor/polar/"
    title="Worldwide Covers Polar Philately Atlas"
    style="display:block;width:100%;height:1600px;border:0;background:#fff"
    loading="lazy">
  </iframe>
</div>
```

Because the blog and GitHub Pages are separate origins, an iframe cannot automatically resize itself without a paired parent-page script. On phones, a taller iframe may be necessary; the direct standalone Atlas page is responsive.

Keep a backup of the original Blogger HTML before replacing the maps. This is an initial selective catalogue, not a complete worldwide COMNAP inventory. Status, climate observations, postmark eligibility and mail facilities require periodic source verification.

### Polar Atlas V2 (20 November 2026)

- The public `polar/` preview was expanded to 55 research stations (36 Antarctic, 11 Arctic and 8 subantarctic) in Version 2. Coordinates are approximate, not a complete or automatically synced COMNAP inventory.
- Cartography was upgraded from linear polar distance to **spherical polar stereographic projection**, with southern hemisphere Natural Earth coastlines, geographic labels and marker collision offsets. Not suitable for navigation.
- **Automatic model temperatures:** Each region requests `current=temperature_2m` from Open-Meteo in batches of at most 12 locations. These are weather-model grid estimates, not station thermometer readings. Current values populate the list and station cards automatically, including data timestamps. Open pages refresh active-region results at approximately 15-minute intervals. No reading is displayed where model coverage is unavailable.
- **Official webcams:** Operator webcam pages are linked for selected stations. Neumayer III retains an experimental in-page iframe view of official still-image camera pages; Bird Island is linked externally because legacy embedded images may be stale. These are not video streams, and cross-origin frame restrictions or outages can prevent their display. A direct operator link always remains.
- COMNAP and national polar programme source references serve as background context, not evidence a research station accepts unsolicited collector mail.
- The existing Blogger polarphilately page is unchanged. After review, replace its old embedded maps with the GitHub `polar/` preview as documented above.

### Polar Atlas V2: source-critical postal-history improvements (20 November 2026)

- The catalogue now contains **58 entries**: 55 research stations and **3 separate postal-history sites** — Port Lockroy (seasonal Penguin Post Office), Grytviken (historic and functioning South Georgia postal location), and Ny-Ålesund (historic post-office building and separately documented modern postal handling).
- The detailed site panel distinguishes documented postal operations from mere research-station existence. It separately lists available sources, postal administrations, cancellation vs. souvenir-cachet caveats, and cautions against inferring permission for unsolicited collector mail. The postal-only filter is an editorial *evidence* filter, not a claim that all other sites have no postal history.
- Coordinate provenance is visible per site: source, date and uncertainty. Neumayer III uses a time-stamped AWI coordinate report from November 2026; Halley VI is displayed approximately at the midpoint of the BAS 12 August 2026 **map bounding box** (not an exact station point); Amundsen–Scott uses an old COMNAP station-area coordinate **near** the geographic South Pole, not an exact 90° S point.
- Flags distinguish operators and are not a legal statement of sovereignty. Operators, postal administrations and national territorial or philatelic designations may differ.
- The AWIPEV camera now links the **Ny-Ålesund regional webcam directory**, with a caveat that its camera is not necessarily aimed at AWIPEV. Bird Island's potentially stale inline iframe has been disabled. Current imagery and the operator's embedding policy remain matters to verify.
- The existing Blogger page at https://www.worldwidecovers.com/p/polarphilately.html has **not** been replaced by this GitHub update. Embed the reviewed atlas via the supplied iframe **only after testing**, preserving the old Blogger page content in a backup.

### Blogger-width layout revision (20 November 2026)

- The station map and postal-history detail panel appear **side by side in a narrow Blogger embed** (where the inner iframe viewport is over 620 CSS pixels); the research/postal site list spans the full available width below them. On narrow phones the page stacks vertically.
- The list has **no separate inner scrollbar**. It shows 12 entries initially at medium/desktop sizes and 6 at phone sizes, with a **Show more** control for incremental expansion. When a map selection is not among the first results, that selected item is temporarily pinned to the visible list while the item count remains bounded.
- Postal evidence is placed before a collapsible **Location, coordinates & official sources** section. The recorded location evidence is preserved, but no longer pushes postal information below the fold.
- Existing Blogger layout and theme (including its sidebar) were not changed. The iframe uses the width made available by Blogger. A fixed-height iframe can still produce inner scrolling on exceptionally long expanded lists or on narrow phones; reducing the separate list scrollbar does not automatically resize the parent iframe.


## Euro-area philatelic source expansion (20 November 2026)

**Country scope:** The 21 EU euro-area members after Bulgaria's accession on 1 January 2026. Membership was checked against the ECB and each country was checked for a record in `postage/rates.json`. The 21-country list intentionally excludes euro-using non-members (Monaco, Andorra, Vatican, San Marino), special overseas postal administrations, and Åland as a separate operator; these may remain in the general catalogue independently.

**Source catalogue:** `sources.json` now contains a primary philatelic bulletin, cancellation catalogue, or official postal programme for all 21 countries. The data is mirrored into `data/sources.js` with ISO country codes, so the public Monitor displays national flags and the country filter. Some official operators primarily publish general stamp-issue notices and do **not** have a confirmed special-postmark bulletin. Such sources are explicitly marked `reference_page` and `enabled:false`.

**Four newly configured automatic importers:**
- **Slovenia** — Pošta Slovenije official trilingual `Bulletin <number>` PDF listings, via existing `official_bulletins` adapter.
- **France** — Philaposte/Le Carré d'Encre `Philinfo` PDF files, via new `official_pdf_links` adapter matching official PDF URL filenames, not plain page words.
- **Luxembourg** — POST Philately `PhilatéLux` PDFs, same URL-based adapter.
- **Malta** — MaltaPost's dated news-table entries for individual **Special Handstamps**, via `official_news_table` adapter. This parser keeps news-table rows isolated so a special-handstamp title cannot be copied onto an adjacent non-philatelic article. The item's publication date is not the cancellation's date of use: always consult the linked article.

Other particularly important **reference-only** sources currently include Croatia's official postmark database (`pregled-zigova`), Lithuania's official stamp and cancellation plan and `Ekspresinformacija` bulletins, Correos Spain's `matasellos` database, ELTA Greece's special-issue and commemorative-cancellation pages, CTT Portugal's issue and first-day-cancellation calendar, and bpost/Bephila Philanews. They should be promoted to automatic monitoring only after a tested import path is available. **Reference only** does not mean an official postmark programme is absent.

In addition to the source directory, seven individual official records were manually added to `data/items.json` and `data/items.js` as `source_reviewed` archive examples (Malta, Slovenia, France, Latvia, Greece, Spain, Lithuania). Historical 2026 records are archival examples; a "news publication" date, "stamp issue" date, and "postmark usage" date must not be conflated. The manually inserted items use the normal URL-based 20-digit SHA256 IDs so later automatic imports should deduplicate them.

**Operating limits:** New importers are configured but no successful full GitHub Actions live collection was observed during this edit. They run with the next regular monitor execution, subject to access restrictions, changing site structure and the existing per-source error log in `data/state.json`. New regression tests in `tests/test_euro_sources.py` are executed by the GitHub Pages workflow. Even for enabled sources, the monitor currently detects issues and notices, **not all individual cancellations buried inside PDFs**. Individual cancellation date/place/deadline extraction requires a later separate stage and human verification.

## Experimental PDF bulletin reader

The daily monitor reads the text layer of directly linked official PDFs (including previously archived PDF links). Install `requirements.txt` before running locally. Each scan handles up to eight documents, up to 80 pages per PDF and up to 12 dated candidate passages per document. New and previously unread documents are prioritized; successful files are rechecked every 30 days, failures after seven days. The reader publishes candidate topic/date pairs with the original bulletin and page link, not verified event dates. Scanned/image-only pages are not OCR-processed. Check the original PDF for deadlines, addresses and layout. PDF scan status is saved in `data/pdf_state.json`. No paid API is required.

### Zero-euro policy and experimental local AI

No external AI inference API, subscription, API key, paid GPU or hosted inference is permitted. The public repository uses only standard GitHub-hosted Linux runners; both monitor and postage workflows skip private repositories. GitHub's pricing can change, so the owner should review the billing policy if GitHub changes its terms.

The monitor downloads the public Apache-2.0 Qwen2.5-1.5B-Instruct GGUF model and pinned llama.cpp CPU release into ephemeral runner storage. The model file is checksum-verified. It is not uploaded, committed or stored in a paid cache. Inference is restricted to loopback (127.0.0.1), with proxies and redirects disabled. The model is not a hosted API. If setup, download or inference fails, the existing PDF keyword reader runs instead. AI-enabled runs analyze at most two documents with up to 12,000 characters per document; keyword-only runs handle up to eight documents. The small model is experimental and can miss or misinterpret announcements. Only source-supported evidence and dates are accepted; every result remains unverified. No OCR is included.

Do not configure the previously suggested Gemini key: it is no longer used. If a key was created, it can be revoked in Google AI Studio. No paid fallback is implemented. The compact monitor groups raw text matches and keeps detailed evidence collapsible.
