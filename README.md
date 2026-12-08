# Strava-Bilanz – Daten-Repo

Neue Aktivität = Datei in `activities/` legen. Den Rest macht GitHub:
die Seite wird komplett neu gebaut und landet automatisch in deinem öffentlichen Pages-Repo.

```
activities/          ← hier kommen alle .gpx und .fit rein (Unterordner erlaubt)
config/names.json    ← Namensregeln (z. B. Adventskalender)
config/all_ultras.csv← Daten für das 24h-Ranking
pipeline/            ← die Skripte, die aus den Dateien die Seite bauen
.github/workflows/   ← der automatische Ablauf
```

## Neue Aktivität hinzufügen

**Am Handy oder PC im Browser:** Repo auf github.com öffnen → Ordner `activities` → *Add file* → *Upload files* → Datei reinziehen → *Commit changes*.
Nach etwa 1–2 Minuten ist die Seite aktualisiert (Fortschritt unter *Actions*).

**Per Git:** Datei nach `activities/` kopieren, `git add`, `git commit`, `git push`.

Dabei gilt automatisch:

- **Doppelte Dateien sind egal.** Überschneiden sich zwei Aufzeichnungen zeitlich zu mehr als der Hälfte, bleibt nur eine. Korrigierte Exporte (Creator enthält „korrigiert“, „Korrektur“, „Flickzeug“, „Routen-Editor“) gewinnen gegen das Original, sonst die Datei mit mehr Punkten. Du kannst also Uhr-Original und korrigierte Version beide reinlegen.
- **Aktivitäten, deren Name mit „Fehler“ beginnt, werden ignoriert.**
- **Kategorie** kommt aus dem Typ in der Datei (Laufen, Skateboard/Inliner, Rad, sonst Wandern & Gehen).
- **Dateien ohne Namen** (z. B. .fit) heißen wie bei Strava, etwa „Lauf am Nachmittag“.

## Namen ändern ohne die Datei anzufassen

`config/names.json`:

```json
{
  "rules": [
    {"cat": "Laufen", "from": "2026-12-01", "to": "2026-12-24", "name": "Adventskalender #{day}"}
  ],
  "dates": {"2027-01-01": "Neujahrslauf"},
  "files": {"Lauf_am_Morgen.fit": "Testlauf mit neuer Uhr"}
}
```

Vorrang: `files` vor `dates` vor `rules`. `{day}`, `{month}`, `{year}` werden aus dem Datum gefüllt.

## Einmalige Einrichtung

1. **Dieses Repo privat anlegen**, z. B. `strava-bilanz-data`, und den Inhalt dieses Ordners hochladen.
   Beim ersten Mal am besten per Git (`git init`, `git add .`, `git commit`, `git push`) – der Browser-Upload nimmt höchstens 100 Dateien auf einmal, `activities/` hat 136. Achte darauf, dass der versteckte Ordner `.github` mit hochgeladen wird.
   Privat, weil die Rohdateien genaue Koordinaten enthalten (Start/Ziel zu Hause).
2. **Token erstellen:** GitHub → Settings → Developer settings → *Fine-grained tokens* → *Generate new token*
   - Repository access: *Only select repositories* → dein **Pages-Repo**
   - Permissions → Repository → **Contents: Read and write**
3. **Im Daten-Repo eintragen:** Settings → Secrets and variables → Actions
   - Tab *Secrets* → *New repository secret*: Name `PAGES_TOKEN`, Wert = der Token
   - Tab *Variables* → *New repository variable*: Name `PAGES_REPO`, Wert = `deinname/deinname.github.io` (bzw. wie dein Pages-Repo heißt)
   - Optional `PAGES_BRANCH`, falls Pages nicht von `main` veröffentlicht
4. Unter *Actions* → *Build Strava-Bilanz* → *Run workflow* einmal von Hand starten. Danach läuft es bei jedem neuen Upload von selbst.

Der Token läuft je nach Einstellung ab (max. 1 Jahr) – dann einfach neu erzeugen und das Secret ersetzen.

## Lokal bauen (PC oder Server)

```
pip install -r pipeline/requirements.txt
bash pipeline/build.sh
```

Ergebnis: `site/index.html`. Gleiches Skript läuft später auch auf dem Pop!_OS-Server, falls SkateMind direkt dorthin hochlädt –
oder SkateMind legt die Datei per GitHub-API in `activities/`, dann baut GitHub wie oben.
