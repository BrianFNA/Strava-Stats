# Strava-Stats

`index.html` wird **automatisch gebaut** – nicht von Hand bearbeiten.

## Neue Aktivität hinzufügen

Datei hochladen, egal wohin im Repo: *Add file* → *Upload files* → .gpx, .fit oder .zip reinziehen → *Commit changes*.
Nach 1–2 Minuten ist die Seite aktuell (Fortschritt unter *Actions*).

Danach räumt der Build selbst auf:

- Jede Aktivität landet in `activities/` als `JJJJ-MM-TT Name.gpx`, mit dem Namen aus der Datei (wie in Strava).
- **Doppelte Dateien sind egal.** Überschneiden sich zwei Aufzeichnungen zeitlich zu mehr als der Hälfte, zählt nur eine. Korrigierte Exporte (Creator mit „korrigiert“, „Korrektur“, „Flickzeug“, „Routen-Editor“) gewinnen, die andere Datei bleibt als `… (Original)` liegen.
- Aufzeichnungen, deren Name mit **„Fehler“** beginnt, werden gelöscht.
- .zip-Archive werden gelesen, aber nicht ausgepackt oder umbenannt.
- Dateien ohne Namen (.fit) heißen wie bei Strava, z. B. „Lauf am Nachmittag“.

## Namen ändern, ohne die Datei anzufassen

`config/names.json` – Vorrang `files` vor `dates` vor `rules`, `{day}`/`{month}`/`{year}` kommen aus dem Datum:

```json
{
  "rules": [{"cat": "Laufen", "from": "2026-12-01", "to": "2026-12-24", "name": "Adventskalender #{day}"}],
  "dates": {"2027-01-01": "Neujahrslauf"},
  "files": {"2026-12-05 Adventskalender #5.gpx": "Testlauf mit neuer Uhr"}
}
```

## Aufbau

```
activities/          Aktivitätsdateien
config/names.json    Namensregeln
config/all_ultras.csv Daten für das 24h-Ranking
pipeline/            Skripte + Seitenvorlage (template.html)
.github/workflows/   automatischer Build
```

Lokal bauen: `pip install -r pipeline/requirements.txt` und `bash pipeline/build.sh` → `site/index.html`.

Hinweis: Das Repo ist öffentlich, die Rohdateien sind also für jeden lesbar.
