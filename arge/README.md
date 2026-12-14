# ARGE Polarphilatelie e.V.

Die beiden deutschsprachigen Ansichten für WordPress werden vom bestehenden Veröffentlichungsablauf bereitgestellt. Die Vereinsseite bindet die Portoliste unter `arge/portoliste/` und den Polar-Atlas unter `arge/polar/` ein. Die Redaktion pflegt Nachrichten und Neuausgaben direkt in WordPress.

## Tarifpflege

Nur Dateien in diesem Ordner bearbeiten. Die Ansicht liest die bereits veröffentlichten Briefdaten. Sie schreibt weder in die gemeinsame Tarifdatei noch in die anderen Seiten.

In `arge/portoliste/index.html` stehen die 33 gemeinsamen Gebiete in `countries` und Indien als Ergänzung in `argeOnly`. Die deutschen Erläuterungen stehen in `notes`. In `rateRows` sind lokale Briefkorrekturen an den veralteten Betrag und den Prüfstand gebunden.

Die Postkartentarife in `cards` sind unabhängig von der gemeinsamen Briefdatei. Pro Schlüssel werden Betrag oder null, Erläuterung, Bestätigung, optional die abweichende Quelle und optional der angekündigte Kartenpreis zum 1. Januar 2027 gepflegt. Ohne abweichende Quelle wird auf die Post des Brieftarifs verwiesen. Unbestätigte Vergleichswerte aus den Vereinsunterlagen sind gekennzeichnet. Die Kartenprüfung vom 14.12.2026 muss bei weiteren Preisänderungen erneuert werden. Nach einem Stichtag bleiben angekündigte Beträge bis zur Bestätigung vorläufig. Danach Grundbetrag, Status, Quelle und Datum ändern und die Ankündigung entfernen.

Der Polar-Atlas kann Wetterdaten von Open-Meteo und externe Kamerabilder laden. WordPress sollte die externen Abrufe erklären und Größenmeldungen nur vom eingebetteten Fenster mit der entsprechenden Herkunft annehmen.
