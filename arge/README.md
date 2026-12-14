# ARGE Polarphilatelie e.V.

Die drei deutschen Ansichten haben zwei eigene HTML-Dateien. Der bestehende Veröffentlichungsablauf liefert beide Dateien aus.

| WordPress-Seite | Pfad relativ zum Projekt auf GitHub Pages |
| --- | --- |
| Portoliste | `arge/portoliste/` |
| Polarphilatelie-Monitor | `arge/portoliste/?ansicht=monitor` |
| Karte | `arge/polar/` |

## Redaktion

Änderungen für die Vereinsseite gehören ausschließlich in diesen Ordner. Der Browser liest die bereits veröffentlichten Tarif-, Stations-, Karten- und Meldungsdaten. Keines der Module schreibt Daten oder ändert die Darstellung außerhalb dieses Ordners.

Die Auswahl der 33 Gebiete steht in `countries`, die deutschen Tarifhinweise in `notes`. Eine abweichende Angabe für die ARGE direkt in `rateRows` an die alte Preisangabe und den Prüfstand binden. Beispiele sind die Europa-Zone von Correo Argentino (14. Dezember 2026) und BAT mit der Tarifübersicht des Falkland Post Service vom 1. Juli 2026. Diese Anpassung entfällt bei neueren Daten. Ankündigungen wechseln am Stichtag nach deutscher Ortszeit zu einem vorläufigen Hinweis.

Der Monitor mischt drei Arten von Einträgen. Die Liste `editorial` enthält redaktionell ausgewählte Termine und Markenausgaben mit Datum und Quelle. Die Portomeldungen werden aus den hinterlegten Tarifwechseln der 33 Gebiete erzeugt. Als Quellenfund erscheinen neue Treffer aus dem öffentlichen Meldungsbestand nur mit Polarstichwort und zugelassener Quellendomäne. Die Prüfung der Quelle, die Aktualisierung des Redaktionsdatums und die Pflege der Termine bleiben redaktionelle Aufgaben. Bei einem Wechsel der Vereinsdomain die Links auf das bisherige Archiv mit umstellen.

Die Karte übersetzt Ortsdaten im Browser. Sie enthält eine externe Wetterabfrage bei Open-Meteo und kann Stationskameras laden. Die WordPress-Einbindung sollte die externen Abrufe erklären. Die Größenmeldungen ARGE_POSTAGE_HEIGHT und ARGE_ATLAS_HEIGHT dürfen nur vom eingebetteten Fenster und dessen konkreter Herkunft übernommen werden.
