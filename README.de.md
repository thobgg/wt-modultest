# wt-modultest

[English](README.md) · **Deutsch**

Prüft ein Zusatzmodul für [webtrees](https://webtrees.net/) gegen eine frische webtrees-Installation – ein Release
wie 2.2.6 oder den aktuellen Entwicklungsstand (`main`, 2.3.0-dev) an einem bestimmten Commit. Ein Befehl, etwa
eine halbe Minute je webtrees-Fassung, nichts einzustellen.

Gedacht für Modulentwickler, die **früh** wissen wollen, was das nächste webtrees für ihr Modul ändert – statt es
am Tag des Erscheinens zu merken.

Ein früher Stand: bisher an zwei Modulen erprobt, unter Linux. Was sich zwischen den Versionen geändert hat:
[CHANGELOG](CHANGELOG.md).

```
python3 modultest.py pfad/zu/meinem-modul
```

Die Ausgabe ist englisch, damit man Funde ohne Übersetzen weitergeben kann. Ein Beispiel steht in der
[englischen Anleitung](README.md).

## Was es tut

1. **Holt webtrees** – eine Release-ZIP oder einen Zweig, Tag oder Commit aus Git samt `composer install`. Ein
   JavaScript-Build ist nicht nötig, die gebauten Dateien liegen im webtrees-Repo. Alles landet in `.cache/`.
2. **Richtet es ein** wie ein Mensch: Einrichtungsassistent, SQLite, ein kleiner erfundener Demobaum, die Konten
   `admin` und `member`. Der eingebaute PHP-Server, nur auf 127.0.0.1.
3. **Hängt das Modul ein** in `modules_v4/` (mehrere Module gehen, etwa ein Modul und das, von dem es abhängt).
   Der Modulordner wird nur gelesen.
4. **Vergleicht den Code des Moduls mit diesem webtrees:** Jede Klasse, statische Methode und Konstante von
   webtrees, die das Modul nennt, wird nachgeschlagen. Was fehlt, steht mit Datei und Zeile im Bericht (`MISSING`) –
   ohne dass das Modul läuft. Aufrufe an Objekten, deren Namen keine Klasse mehr kennt, stehen als `UNKNOWN` dabei.
   Fragt das Modul vorher nach (`method_exists`, `class_exists`), ist es eine Weiche für mehrere Fassungen
   (`guarded`) und kein Fund. Was webtrees als `@deprecated` markiert, wird ebenfalls genannt.
5. **Geht durch alle erreichbaren Seiten** als Gast, Mitglied und Verwalter (nur GET, keine Formulare; jede Art
   von Seite mit ein paar Beispielen), auch durch die Seiten des
   Moduls, und meldet jede Seite, die scheitert, mit Meldung und Fundstelle.
6. **Liest das PHP-Fehlerprotokoll** (Warnungen, Deprecations).
7. **Vergleicht die Typen beider webtrees-Fassungen**, für alles, was das Modul aufruft: eine Methode, die jetzt
   ein Enum statt einer Zeichenkette liefert, ein Parameter, der eines verlangt (`CHANGED`), eine Bibliothek, die
   webtrees nicht mehr mitliefert (`LIBRARY`). Die Namen gibt es noch, deshalb fiele es sonst erst auf, wenn der
   Code läuft. Es zählt nur, was das Modul wirklich übergibt: Ein geänderter Parameter mit Vorgabewert, den es nie
   nutzt, wird nicht gemeldet.
8. **Prüft jede gescheiterte Seite auf der anderen webtrees-Fassung gegen.** Im Bericht steht, ob dieselbe Seite
   dort auch scheitert – ein alter Fehler sieht so nie wie ein neuer aus. Die Seiten werden in fester Reihenfolge
   besucht; zwei Läufe auf demselben Stand liefern dasselbe Ergebnis.

Jeder Fund trägt `[module]`, `[module (in the call stack)]` oder `[webtrees]`. Das Letzte passiert ohne Zutun des
Moduls; das ist kein Fehler des Moduls und kann eine Meldung an webtrees wert sein – nachdem man es auf einer
Installation ohne das Modul nachgeprüft hat.

## Aufruf

```
python3 modultest.py MODUL [MODUL ...] [-w WEBTREES] [--keep] [--json DATEI] [--pages N] [--php PHP] [--repo URL]
```

| `-w` | prüft gegen |
| - | - |
| `2.2.6` | dieses Release |
| `main` | den aktuellen Entwicklungsstand; der Bericht nennt Commit und Datum |
| eine 40-stellige Commit-ID | genau diesen Commit – so findet man heraus, seit wann etwas bricht |
| `datei.zip` / ein Ordner | eine eigene webtrees-ZIP oder lauffähige Installation |

Ohne `-w`: 2.2.6 und `main`. Mit `--keep` bleibt die letzte Installation zum Durchklicken an (Adresse und Passwort
werden genannt). Mit `--repo` gegen einen Fork.

Rückgabewert 0: nichts am Modul gefunden, 1: Funde am Modul, 2: webtrees ließ sich nicht einrichten.

**Braucht** Python 3.9+, git und PHP, wie webtrees es braucht (8.3+ mit `pdo_sqlite`, `intl`, `mbstring`, `gd`,
`curl`, `xml`). Composer wird nach `.cache/` geladen, wenn er nicht installiert ist.

**Jede Nacht von selbst:** [`vorlagen/modultest.yml`](vorlagen/modultest.yml) nach `.github/workflows/` des eigenen
Moduls kopieren. GitHub prüft dann jede Nacht gegen den aktuellen `main` und meldet sich, sobald es scheitert.

## Was es nicht kann

- Typen werden an der Signatur verglichen, nicht am Ablauf des Codes. `CHANGED` heißt: Ein Aufruf bekommt oder
  übergibt jetzt einen anderen Typ. Ob das bricht, hängt davon ab, was das Modul damit tut. Ein Vergleich zweier
  Enums, der still immer falsch ist, sieht genauso aus wie eine harmlose Änderung.
- Aufrufe an Objekten (`$tree->irgendwas()`) lassen sich keiner Klasse zuordnen. Die Klasse im Bericht ist aus dem
  Methodennamen geraten; sehr häufige Namen (`->get()`, `->name()`) bleiben außen vor.
- Der Typvergleich braucht zwei Fassungen in einem Lauf (das ist die Voreinstellung). Mit einem einzelnen `-w` gibt
  es nichts zu vergleichen.
- Ein Modul, das vor allem JSON für eine App liefert, hat kaum Seiten zum Durchgehen. Dort trägt der Code-Vergleich,
  und den Rest zeigen nur eigene Tests.
- Es läuft kein JavaScript. Ein Modul, dessen Seiten erst im Browser brechen, besteht hier.
- Formulare werden nicht abgeschickt, nichts wird bearbeitet. Was ein Modul bei POST tut, braucht eigene Tests.
- Die Testdatenbank ist SQLite. Fehler, die nur mit MySQL oder PostgreSQL auftreten, bleiben verborgen, und einige
  Seiten von webtrees scheitern mit SQLite von sich aus (im Bericht `[webtrees]`).

Ein durchgespieltes Beispiel mit allem, was das Werkzeug fand und was nicht:
[Fallbeispiel api4webtrees](docs/beispiel-api4webtrees.md).

## Was es nicht ist

Kein Urteil über webtrees und keine Liste, welche fremden Module laufen. Ein Entwicklungszweig darf sich ändern;
das Werkzeug sagt einem Modulentwickler nur, was sich für *sein* Modul geändert hat und wann.

webtrees stammt von Greg Roach und dem webtrees-Team. Dieses Werkzeug gehört nicht zu webtrees.

## Lizenz

GPL-3.0-or-later, wie webtrees. Siehe [LICENSE](LICENSE).
