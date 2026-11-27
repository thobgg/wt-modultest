# wt-modultest

[English](README.md) · **Deutsch**

Prüft ein Zusatzmodul für [webtrees](https://webtrees.net/) gegen eine frische webtrees-Installation – ein Release
wie 2.2.6 oder den aktuellen Entwicklungsstand (`main`, 2.3.0-dev) an einem bestimmten Commit. Ein Befehl, etwa
eine halbe Minute je webtrees-Fassung, nichts einzustellen.

Gedacht für Modulentwickler, die **früh** wissen wollen, was das nächste webtrees für ihr Modul ändert – statt es
am Tag des Erscheinens zu merken.

Ein früher Stand: bisher an neun Modulen erprobt, unter Linux. Was sich zwischen den Versionen geändert hat:
[CHANGELOG](CHANGELOG.md).

## Schnellstart

```
git clone https://github.com/thobgg/wt-modultest
cd wt-modultest
python3 modultest.py /pfad/zu/meinem-modul
```

`/pfad/zu/meinem-modul` ist der Ordner, in dem die `module.php` liegt – der, den man nach `modules_v4/` kopieren
würde. Es wird nichts installiert und nichts außerhalb des Ordners `wt-modultest` geschrieben; der Modulordner wird
nur gelesen.

Der erste Lauf lädt webtrees 2.2.6 und den aktuellen `main` (rund 250 MB nach `.cache/`) und dauert je
nach Verbindung eine bis einige Minuten. Danach dauert ein Lauf etwa eine Minute.

**Nötig sind** Python 3.9 oder neuer, git und PHP, wie webtrees es braucht (8.3 oder neuer).

- Debian/Ubuntu: `sudo apt install git python3 php-cli php-sqlite3 php-intl php-mbstring php-gd php-curl php-xml php-zip`
- macOS: `brew install git python php`
- Windows: [WSL](https://learn.microsoft.com/windows/wsl/install) nehmen und die Zeile für Debian/Ubuntu. Unter
  Windows selbst ist es nicht erprobt, und das Einhängen des Modulordners braucht dort besondere Rechte.

Composer wird nach `.cache/` geladen, wenn er nicht installiert ist.

## Den Bericht lesen

Die Ausgabe ist englisch, damit man Funde ohne Übersetzen weitergeben kann.

```
=== webtrees main@b6b4742bd0 (2026-11-04) ===

  Module _my-module_
    loaded by webtrees: yes
    webtrees API used by the module: 3178 references checked, 2 missing, 0 unknown, 0 deprecated, 0 guarded
      MISSING     Fisharebest\Webtrees\I18N::activeLocales()   (MyModule.php:405)
      MISSING     Fisharebest\Webtrees\I18N::comparator()   (src/Places.php:141)

  Pages visited as guest, member and admin: 667, failing: 1
    [module (in the call stack)] HTTP 500, 1x (admin)
      Route "Fisharebest\Webtrees\Http\RequestHandlers\ControlPanel" not found.
      at /app/Http/Routing/RouteCollection.php:85
      e.g. http://127.0.0.1:53617/index.php?route=%2Fmodule%2F_my-module_%2FAdmin
      same page on webtrees 2.2.6: works there (HTTP 200)

    Types changed since webtrees 2.2.6 in what the module calls (the names still exist): 2 to check
      CHANGED     ->sex()  [Individual]   returns Sex (was string)   (src/Persons.php:81, 12 calls)
      CHANGED     response()   parameter 2 $code: HttpStatusCode (was int)   (src/Api.php:366)
```


| Im Bericht | Heißt | Was tun |
| - | - | - |
| `loaded by webtrees: yes` | webtrees hat das Modul gefunden und gestartet | – |
| `MISSING` | eine Klasse, statische Methode oder Konstante von webtrees, die der Code nennt, gibt es in diesem webtrees nicht | ersetzen; Datei und Zeile stehen dabei |
| `UNKNOWN` | eine Methode an einem Objekt, die in diesem webtrees keine Klasse mehr hat | herausfinden, was sie ersetzt |
| `CHANGED` | den Namen gibt es noch, aber er liefert oder verlangt einen anderen Typ als im anderen webtrees | jeden Aufruf ansehen: Kommt der Code mit dem neuen Typ zurecht? |
| `LIBRARY` | eine Klasse aus einer Bibliothek, die webtrees nicht mehr mitliefert | ohne sie auskommen oder sie selbst mitbringen |
| `guarded` | gibt es hier nicht, aber der Code fragt vorher nach (`method_exists`, `class_exists`) | nichts – so unterstützt ein Modul zwei Fassungen |
| `JS GLOBAL` | eine JavaScript-Bibliothek, die webtrees nicht mehr bereitstellt, etwa jQuery (`$`) | selbst mitliefern oder die Stellen umschreiben; bricht erst im Browser |
| `JS API` | eine `webtrees.*`-Funktion in JavaScript, die es nicht mehr gibt | den Ersatz nehmen |
| `deprecated` | webtrees kündigt an, dass es wegfällt | Ersatz einplanen |
| `[module]` | eine Seite ist im Modul gescheitert | beheben; Meldung und Fundstelle stehen dabei |
| `[module (in the call stack)]` | eine Seite ist in webtrees gescheitert, aber das Modul hat den Aufruf ausgelöst | meist ein geänderter webtrees-Aufruf im eigenen Code |
| `[webtrees]` | eine Seite ist ohne Zutun des Moduls gescheitert | nicht das Problem des Moduls; siehe Hinweis im Bericht |
| `same page on …: works there` | die gescheiterte Seite läuft auf dem anderen webtrees | ein neuer Bruch |
| `same page on …: fails there too` | die Seite scheitert auf beiden | ein alter Fehler, nicht durch die neue Fassung |

`MISSING`, `UNKNOWN`, `JS GLOBAL`, `JS API` und gescheiterte Seiten mit `[module…]` zählen als Fund (Rückgabewert 1). `CHANGED` und
`LIBRARY` sind Hinweise: Sie sagen, wo man hinsehen muss.

Ein durchgespieltes Beispiel an einem echten Modul, mit allem, was das Werkzeug fand und was nicht:
[Fallbeispiel api4webtrees](docs/beispiel-api4webtrees.md).

## Was es tut, Schritt für Schritt

1. **Holt webtrees** – eine Release-ZIP oder einen Zweig, Tag oder Commit aus Git samt `composer install`. Ein
   JavaScript-Build ist nicht nötig, die gebauten Dateien liegen im webtrees-Repo. Alles landet in `.cache/`.
2. **Richtet es ein** wie ein Mensch (ein Theme-Modul wird als Theme der Seite eingeschaltet): Einrichtungsassistent, SQLite, ein kleiner erfundener Demobaum, die Konten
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
8. **Vergleicht das JavaScript, das webtrees bereitstellt** (globale Namen wie jQuery, Funktionen unter
   `webtrees.*`), zwischen beiden Fassungen und findet, was das Modul davon nutzt (`JS GLOBAL`, `JS API`) – in
   seinen Skripten und Vorlagen, ohne Browser.
9. **Prüft jede gescheiterte Seite auf der anderen webtrees-Fassung gegen.** Im Bericht steht, ob dieselbe Seite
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
- Es läuft kein JavaScript. Was webtrees dem JavaScript bereitstellt, wird am Namen verglichen (siehe oben); ein
  Fehler, der erst beim Ausführen im Browser auftritt, wird nicht gefunden.
- Formulare werden nicht abgeschickt, nichts wird bearbeitet. Was ein Modul bei POST tut, braucht eigene Tests.
- Die Testdatenbank ist SQLite. Fehler, die nur mit MySQL oder PostgreSQL auftreten, bleiben verborgen, und einige
  Seiten von webtrees scheitern mit SQLite von sich aus (im Bericht `[webtrees]`).

## Was es nicht ist

Kein Urteil über webtrees und keine Liste, welche fremden Module laufen. Ein Entwicklungszweig darf sich ändern;
das Werkzeug sagt einem Modulentwickler nur, was sich für *sein* Modul geändert hat und wann.

webtrees stammt von Greg Roach und dem webtrees-Team. Dieses Werkzeug gehört nicht zu webtrees.

## Häufige Fragen

**Läuft es unter Windows oder macOS?**
Erprobt ist es nur unter Linux, lokal und auf den Ubuntu-Rechnern von GitHub. macOS und Windows (auch WSL) sind nicht
erprobt; Rückmeldungen sind willkommen.

**Führt es mein JavaScript aus?**
Nein. Es vergleicht, was webtrees dem JavaScript bereitstellt (globale Namen wie jQuery, Funktionen unter
`webtrees.*`), mit den Namen, die die Skripte und Vorlagen des Moduls benutzen. Ein Fehler, der erst beim Ausführen im
Browser auftritt, wird nicht gefunden.

**Und MySQL oder PostgreSQL?**
Die Testinstallation nutzt SQLite. Fehler, die nur mit einer anderen Datenbank auftreten, bleiben verborgen.

**Sagt es mir, wie eine umbenannte Klasse jetzt heißt?**
Nein. Es meldet, dass der alte Name fehlt, mit Datei und Zeile. Der neue Name steht im webtrees-Quelltext; viele
Request-Handler etwa sind auf `main` von `Http\RequestHandlers` nach `Http\Controllers` gewandert.

**Kann es Fehlalarme geben?**
Ja. `CHANGED` ist ein Hinweis, kein Urteil: Ob ein geänderter Typ bricht, hängt davon ab, was der Code damit tut. Bei
Aufrufen an Objekten wird die Klasse aus dem Methodennamen geraten. Ob eine Versionsweiche als `guarded` erkannt wird,
hängt an Mustern wie `method_exists()`, `class_exists()` und `version_compare()`.

**Ist es sicher? Schickt es Daten weg?**
Es lädt webtrees von GitHub (bei einem Git-Stand auch dessen Bibliotheken über Composer), richtet es mit erfundenen
Testdaten in `.work/` ein und startet den eingebauten PHP-Server nur auf 127.0.0.1. Der Code des Moduls läuft in
dieser Testinstallation, so wie er in webtrees laufen würde. Der Modulordner wird nur gelesen; nichts davon wird
irgendwohin geschickt.

**Kann es den `conflict`-Eintrag für die Modulliste erzeugen?**
Nicht von selbst. Mit `--json DATEI` schreibt es das vollständige Ergebnis maschinenlesbar heraus; darauf können
andere Werkzeuge aufbauen.

**Kann GitHub es automatisch laufen lassen?**
[`vorlagen/modultest.yml`](vorlagen/modultest.yml) ist eine Vorlage für einen nächtlichen Lauf. Dieselben Schritte
laufen jede Nacht im Selbsttest dieses Repos; im Repo eines Moduls ist die Vorlage noch nicht erprobt.

**Mein Modul braucht ein anderes Modul. Was nun?**
Beide Ordner angeben, dann werden beide in `modules_v4/` eingehängt:
`python3 modultest.py pfad/zu/meinem-modul pfad/zum-anderen-modul`

## Lizenz

GPL-3.0-or-later, wie webtrees. Siehe [LICENSE](LICENSE).
