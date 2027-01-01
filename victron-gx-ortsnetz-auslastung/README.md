# Ortsnetz-Auslastung für Victron GX

Dieses Python-Script läuft direkt auf einem Victron-GX-Gerät mit Venus OS, zum Beispiel Cerbo GX. Es liest Netzspannungen und Frequenz über den lokalen D-Bus und sendet die Messung sofort nach dem Start und danach alle fünf Minuten an die Ortsnetz-Auslastung-API.

## Voraussetzungen

- Victron GX mit Venus OS und SSH-Zugang als `root`
- VE.Bus-Gerät (Multi/Quattro) oder Victron-Netzzähler
- Internetzugang des GX-Geräts
- Konfigurierte Koordinaten des Messorts

Das Script nutzt das auf Venus OS vorhandene Python-`dbus`-Modul; es sind keine zusätzlichen Python-Pakete erforderlich.

## Datenquellen

Das Script sucht in dieser Reihenfolge:

1. Netzzähler: `com.victronenergy.grid.*`, Pfade `/Ac/L1..L3/Voltage` und `/Ac/Frequency`
2. VE.Bus: `com.victronenergy.vebus.*`, Pfade `/Ac/ActiveIn/L1..L3/V` und `/Ac/ActiveIn/L1/F`

Ungültige oder nicht vorhandene Phasen werden mit `-1` übertragen. Das ist für einphasige Messungen vorgesehen, auch auf L2 oder L3. Fehlt eine Phase, obwohl seit dem Start mehrere gemessen wurden, steht zusätzlich eine Warnung im Log. Ist keine Phase gültig, wird kein Upload durchgeführt.

## Installation

1. Per SSH als `root` anmelden.
2. Zielordner anlegen und Script kopieren:

   ```sh
   mkdir -p /data/ortsnetz
   ```

   Das Script nach `/data/ortsnetz/ortsnetz-victron-gx.py` kopieren.

3. Script ausführbar machen:

   ```sh
   chmod +x /data/ortsnetz/ortsnetz-victron-gx.py
   ```

4. Im Konfigurationsblock des Scripts mindestens `LATITUDE` und `LONGITUDE` eintragen; ohne sie startet das Script nicht. `PLANT_KWP` und `PV_FORECAST_KWH` sind optional.
5. Einmalig testen:

   ```sh
   python3 /data/ortsnetz/ortsnetz-victron-gx.py --once
   ```

   Der Exit-Code ist 0, wenn die API die Messung angenommen hat, sonst 1 (2 ohne Koordinaten).

6. Autostart in `/data/rc.local` ergänzen:

   ```sh
   #!/bin/sh
   nohup python3 /data/ortsnetz/ortsnetz-victron-gx.py >> /data/ortsnetz/ortsnetz-victron-gx.log 2>&1 &
   ```

7. Datei ausführbar machen und GX neu starten:

   ```sh
   chmod +x /data/rc.local
   ```

Alle Dateien liegen unter `/data` und bleiben damit bei Venus-OS-Updates erhalten.

## SD-Karte schonen

Für den Dauerbetrieb ist ein Logfile unter `/data` meist nicht nötig und erzeugt regelmäßige Schreibzugriffe auf die SD-Karte. Den Prozess daher vorzugsweise ohne Log starten:

```sh
nohup python3 /data/ortsnetz/ortsnetz-victron-gx.py > /dev/null 2>&1 &
```

`/tmp` vermeidet zwar SD-Karten-Zugriffe, liegt aber im RAM und kann sich bei dauerhaftem Logging füllen. Daher nur für kurze Fehlersuchen verwenden.

## Konfiguration

```python
LATITUDE = None           # Pflicht, z. B. 52.520008
LONGITUDE = None          # Pflicht, z. B. 13.404954
PLANT_KWP = None          # optional: tatsächliche installierte PV-Leistung in kWp
PV_FORECAST_KWH = None    # optional, z. B. 24.5; nur mit PLANT_KWP, täglich zu aktualisieren
SMARTMETER_MODEL = "Victron GX"
INTERVAL_S = 300          # Minimum 300
```

`PV_FORECAST_KWH` ist die Prognose für den heutigen Tag. Sie wird nur mit `PLANT_KWP` und bis 10 kWh je kWp gesendet, weil die API sonst die ganze Messung ablehnt.
Bei einer ungültigen Anlagengröße sendet das Script die Messwerte ohne Anlagengröße und Prognose. Gültig sind Werte über 0 bis einschließlich 1000 kWp.

Koordinaten lassen sich über [OpenStreetMap](https://www.openstreetmap.org/) bestimmen: Ort suchen, mit der rechten Maustaste auf die Karte klicken und **„Abfrage starten“** wählen.

## Fehleranalyse

- `Keine gültige Spannung`: VE.Bus- oder Netzzählerdienst ist nicht verfügbar oder liefert keinen plausiblen Wert.
- `Warnung: L2 ohne gültige Spannung`: Die Phase fehlt oder liegt außerhalb von 150–300 V, obwohl seit dem Start mehrere Phasen gemessen wurden.
- `HTTP ...`: Die API hat den Request abgelehnt; Antwort im Log prüfen.
- `Übertragung fehlgeschlagen`: Internetzugang, DNS und Systemzeit des GX-Geräts prüfen.
- `Fehler: ...`: D-Bus-Abfrage oder Übertragung wurde abgebrochen. Das Script läuft weiter und versucht es im nächsten Intervall erneut.

Das Log liegt bei obigem Autostart unter `/data/ortsnetz/ortsnetz-victron-gx.log`.

## Test

`python3 test_victron_gx.py` prüft das Script ohne GX-Gerät und ohne Netzwerk.
