# Fallbeispiel: api4webtrees und webtrees 2.3

**Deutsch** · [English](case-study-api4webtrees.md)

Wie wt-modultest arbeitet, gezeigt an einem echten Modul: [api4webtrees](https://github.com/thobgg/api4webtrees),
eine JSON-Schnittstelle für Apps, rund 7.800 Zeilen PHP. Alle Ausgaben unten sind echte Läufe vom 14.11.2026 mit api4webtrees 1.26.0
(vorher) und dem korrigierten Stand (nachher, erschienen als 1.27.0).

## 1. Ausgangslage

Das Modul läuft auf webtrees 2.2.6, hat eigene Tests und galt als „für 2.3 vorbereitet“: Der geänderte Routenname
war schon abgefangen, und ein unter 2.3-dev gemeldeter Fehler war behoben. Gegen den aktuellen `main` war es noch
nicht geprüft.

## 2. Ein Befehl

```
python3 modultest.py ../api4webtrees
```

Nach gut einer Minute, für 2.2.6:

```
=== webtrees 2.2.6 ===

  Module _api4webtrees_
    loaded by webtrees: yes
    webtrees API used by the module: 3178 references checked, 0 missing, 0 unknown, 0 deprecated, 2 guarded
      guarded     ->getBarcodeObj()  (on an object)   (src/AppPages.php:464)
      guarded     ->getSvgCode()  (on an object)   (src/AppPages.php:464)

  Pages visited as guest, member and admin: 769, failing: 1
    [webtrees] HTTP 500, 1x (admin)
      SQLSTATE[HY000]: General error: 1 no such function: LEAST (… SQL: select GROUP_CONCAT(f_id) AS xrefs …)
      at …/vendor/illuminate/database/Connection.php:838
      e.g. http://127.0.0.1:45015/index.php?route=%2Ftree%2Fdemo%2Fduplicates
      same page on webtrees main@b6b4742bd0 (2026-11-04): fails there too (HTTP 500)

Result: nothing found in the module
```

und für den aktuellen Entwicklungsstand:

```
=== webtrees main@b6b4742bd0 (2026-11-04) ===
    'main' looked up just now: this is its newest commit

  Module _api4webtrees_
    loaded by webtrees: yes
    webtrees API used by the module: 3178 references checked, 12 missing, 4 unknown, 0 deprecated, 2 guarded
      MISSING     Fisharebest\Webtrees\I18N::activeLocales()   (Api4WebtreesModule.php:405)
      MISSING     Fisharebest\Webtrees\Http\RequestHandlers\ControlPanel   (resources/views/admin.phtml:5 and 1 more)
      MISSING     Fisharebest\Webtrees\Http\RequestHandlers\ModulesAllPage   (resources/views/admin.phtml:6 and 1 more)
      MISSING     Fisharebest\Webtrees\Auth::PRIV_PRIVATE   (src/JsonBuilders.php:138 and 3 more)
      MISSING     Fisharebest\Webtrees\Auth::PRIV_USER   (src/JsonBuilders.php:138 and 1 more)
      MISSING     Fisharebest\Webtrees\Auth::PRIV_HIDE   (src/MergeActions.php:235 and 3 more)
      MISSING     Fisharebest\Webtrees\Auth::PRIV_USER   (src/MessageActions.php:330)
      MISSING     Fisharebest\Webtrees\Services\MessageService::CONTACT_METHOD_NONE   (src/MessageActions.php:331)
      MISSING     Fisharebest\Webtrees\I18N::comparator()   (src/PlaceActions.php:141 and 2 more)
      MISSING     Fisharebest\Webtrees\Auth::PRIV_HIDE   (src/ReadActions.php:1105)
      MISSING     Fisharebest\Webtrees\I18N::comparator()   (src/ReadActions.php:1264 and 1 more)
      MISSING     Fisharebest\Webtrees\Auth::PRIV_HIDE   (src/WriteActions.php:1388 and 4 more)
      UNKNOWN     ->thumbnailNeedsWatermark()  (on an object)   (src/JsonBuilders.php:177)
      UNKNOWN     ->thumbnailNeedsWatermark()  (on an object)   (src/ReadActions.php:338)
      UNKNOWN     ->cover()  (on an object)   (src/ReadActions.php:359)
      UNKNOWN     ->encodeByMediaType()  (on an object)   (src/ReadActions.php:360)
      guarded     Fisharebest\Webtrees\Fact::sortFacts()   (src/JsonBuilders.php:1149)
      guarded     ->getBarcodeSVGcode()  (on an object)   (src/AppPages.php:460)

  Pages visited as guest, member and admin: 667, failing: 2
    [module (in the call stack)] HTTP 500, 1x (admin)
      Route "Fisharebest\Webtrees\Http\RequestHandlers\ControlPanel" not found.
      at /app/Http/Routing/RouteCollection.php:85
      e.g. http://127.0.0.1:53617/index.php?route=%2Fmodule%2F_api4webtrees_%2FAdmin
      same page on webtrees 2.2.6: works there (HTTP 200)
    [webtrees] HTTP 500, 1x (admin)
      SQLSTATE[HY000]: General error: 1 no such function: LEAST (…)
      e.g. http://127.0.0.1:53617/index.php?route=%2Ftree%2Fdemo%2Fduplicates
      same page on webtrees 2.2.6: fails there too (HTTP 500)

Result: findings in the module
```

## 3. Den Bericht lesen

- **`loaded by webtrees: yes`** – das Modul wird geladen. Wäre es das nicht, stünde es hier, und man müsste nicht
  weitersuchen.
- **`MISSING`** – das Modul nennt eine Klasse, statische Methode oder Konstante von webtrees, die es auf `main`
  nicht mehr gibt. Das Modul wurde dafür nicht ausgeführt; die Liste gilt auch für Code, den kein Test und kein
  Klick erreicht. `and 3 more`: dieselbe Sache steht in der Datei noch dreimal.
- **`UNKNOWN`** – ein Aufruf an einem Objekt (`$x->thumbnailNeedsWatermark()`), dessen Namen in diesem webtrees
  keine einzige Klasse mehr kennt. Hier sind es zwei Ursachen: webtrees hat die Methode entfernt, und webtrees
  liefert die Bildbibliothek Intervention Image nicht mehr mit (`cover()`, `encodeByMediaType()`).
- **`guarded`** – gibt es in diesem webtrees nicht, aber das Modul fragt vorher nach (`class_exists`,
  `method_exists`). Das ist eine Weiche für mehrere Fassungen und kein Fund. `Fact::sortFacts()` war im Modul
  schon so abgesichert, bevor es jemand gegen `main` geprüft hat.
- **Der Gang durch die Seiten findet nur eine dieser Stellen**: die Einstellungsseite des Moduls. Alles andere
  liegt hinter JSON-Endpunkten, die erst eine App aufruft. Ohne den Abgleich wäre das Modul mit einer einzigen
  kaputten Seite durchgegangen – und die Apps hätten bei fast jedem Aufruf einen Fehler bekommen.
- **`[module (in the call stack)]`** – der Fehler wird in webtrees geworfen, aber eine Datei des Moduls hat ihn
  ausgelöst (hier `admin.phtml`, das eine Route nach einer Klasse sucht, die es nicht mehr gibt).
- **`[webtrees]`** – „Duplikate suchen“ scheitert mit SQLite, auf 2.2.6 genauso wie auf `main`, ohne Zutun des
  Moduls. Das ist keine Aufgabe für das Modul und zählt nicht zum Ergebnis.
- **`same page on …`** – jede gescheiterte Seite wird auf der anderen Fassung gegengeprüft. Die Einstellungsseite
  läuft auf 2.2.6 und scheitert auf `main`: ein neuer Bruch. „Duplikate suchen“ scheitert auf beiden: ein alter Fehler.

## 4. Seit wann?

`-w` nimmt auch einen einzelnen Commit. Für `I18N::comparator()` nennt die Geschichte von `app/I18N.php` den Commit
`35bbfee753` vom 05.08.2026, „Remove deprecated code“. Gegenprobe mit dem Commit davor und dem Commit selbst:

```
python3 modultest.py ../api4webtrees -w e4a78c97aed73cf9c223d29a6184c639c363494f -w 35bbfee75364be4c50636ac6fbfe87f77beb5369
```

Davor ist `comparator()` da, danach fehlt es: Dieser eine Commit hat es entfernt, zusammen mit `sortFacts()`, für das
das Modul schon eine Weiche hatte. Alle Stellen im Überblick:

| Was | Ersatz | webtrees-Commit |
| - | - | - |
| `ImageFactory::thumbnailNeedsWatermark()` | `Auth::needsWatermark($tree, $user)` | `522967a0c7`, 10.07.2026 |
| Intervention Image (in `vendor/`) | GD direkt | `37fefe8425`, 10.07.2026 |
| `I18N::activeLocales()` | `array_keys(I18N::activeLanguages())` | `73cf3b3325`, 22.07.2026 |
| `Auth::PRIV_PRIVATE`, `PRIV_USER`, `PRIV_HIDE` | `Enums\AccessLevel::Public`, `Member`, `Hidden` | `e787f3b024`, 30.07.2026 |
| `MessageService::CONTACT_METHOD_NONE` | `Enums\ContactMethod::None` | `00df045fbc`, 31.07.2026 |
| `I18N::comparator()` | `I18N::compare()` | `35bbfee753`, 05.08.2026 |
| `Fact::sortFacts()` | `FactSortService::sort()` | `35bbfee753`, 05.08.2026 |
| `RequestHandlers\ControlPanel`, `ModulesAllPage` | `Controllers\ControlPanel`, `ModulesAll` | `58f2f02297`, 05.08.2026 |

Alles zwischen dem 10. Juli und dem 5. August. Eine Prüfung gegen `main` von Anfang Juli hätte davon noch nichts
gezeigt, eine von Mitte August alles.

Nebenbei: Auf 2.2.6 meldet der Abgleich `0 deprecated`. Die entfernten Funktionen waren im Release nicht als
`@deprecated` markiert; eine Vorwarnung gab es dort nicht. Die einzige Vorwarnung ist der Blick auf `main`.

## 5. Beheben, sodass beide Fassungen laufen

Die Stellen sind in eine Klasse `Compat` gewandert: Das Modul ruft `Compat::…`, und nur dort steht, was welche
webtrees-Fassung braucht. Der nächste Bruch trifft dann eine Datei statt sieben.

Eine entfernte Methode:

```php
// vorher, an fünf Stellen
$comparator = I18N::comparator();

// nachher: Compat.php
public static function comparator(): Closure
{
    if (method_exists(I18N::class, 'comparator')) {
        return I18N::comparator();                                             // webtrees 2.2
    }

    return static fn (string $x, string $y): int => I18N::compare($x, $y);     // webtrees 2.3
}
```

Eine Konstante, die ein Enum wurde:

```php
// vorher
foreach ($person->facts([], false, Auth::PRIV_HIDE, true) as $fact) {

// nachher
foreach ($person->facts([], false, Compat::hidden(), true) as $fact) {

// Compat.php - HIDDEN = -1, ACCESS_LEVEL = 'Fisharebest\Webtrees\Enums\AccessLevel'
private static function level(int $value): int|BackedEnum
{
    if (enum_exists(self::ACCESS_LEVEL)) {
        return (self::ACCESS_LEVEL)::from($value);     // webtrees 2.3: das Enum mit demselben Zahlenwert
    }

    return $value;                                     // webtrees 2.2: die Zahl
}
```

## 6. Erneut prüfen

```
=== webtrees 2.2.6 ===
    webtrees API used by the module: 3181 references checked, 0 missing, 0 unknown, 0 deprecated, 5 guarded
  Pages visited as guest, member and admin: 769, failing: 1      ([webtrees], SQLite)

=== webtrees main@b6b4742bd0 (2026-11-04) ===
    webtrees API used by the module: 3181 references checked, 0 missing, 0 unknown, 0 deprecated, 3 guarded
      guarded     Fisharebest\Webtrees\I18N::comparator()   (src/Compat.php:93)
      guarded     Fisharebest\Webtrees\I18N::activeLocales()   (src/Compat.php:110)
      guarded     Fisharebest\Webtrees\Fact::sortFacts()   (src/Compat.php:126)
  Pages visited as guest, member and admin: 667, failing: 1      ([webtrees], SQLite)

Result: nothing found in the module
```

Die Einstellungsseite läuft wieder. Die Weichen stehen als `guarded` im Bericht: Man sieht, welche alten Namen das
Modul noch mitführt und entfernen kann, sobald es 2.2 nicht mehr unterstützt.

## 7. Dranbleiben

Mit [`vorlagen/modultest.yml`](../vorlagen/modultest.yml) in `.github/workflows/` läuft die Prüfung jede Nacht gegen
den `main` dieses Tages. Der nächste Bruch fällt dann am Tag danach auf, mit dem Commit im Bericht – und nicht
erst gesammelt in einem Haufen von sechzehn.

## 8. Was das Werkzeug nicht gefunden hat

Das ist der wichtigste Abschnitt. Nach den gemeldeten Stellen liefen die eigenen Tests des Moduls gegen `main` –
und 51 von 69 schlugen fehl. Die Ursachen sah wt-modultest nicht:

- **Aus einer Zeichenkette wurde ein Enum.** `Individual::sex()` liefert auf `main` `Enums\Sex` statt `'M'`,
  `RelationIsDescriptor::values()` verlangt eines, und die Helfer `response()` und `redirect()` nehmen den
  Statuscode als `Enums\HttpStatusCode` statt als Zahl. Die Namen gibt es alle noch; der Fehler entsteht erst beim
  Aufruf, als `TypeError`.
- **Ein Bruch ganz ohne Fehler.** `$module->accessLevel() >= $user_level` vergleicht auf `main` zwei Enums, und PHP
  antwortet darauf immer mit `false`. Die Liste der verfügbaren Module wäre auf 2.3 leer gewesen – kein Fehler 500,
  kein roter Test, nur eine leere Antwort an die App.
- **Ein verschluckter Fehler.** Die fehlende Bildbibliothek fing ein `catch (Throwable)` im Modul ab; die Route
  antwortete brav mit „kein Portrait“. (Diese Stelle meldet wt-modultest inzwischen als `UNKNOWN`.)
- **Ein Ersatz, der sich anders verhält.** Für die fehlende Bildbibliothek schneidet das Modul auf `main` die Portraits
  direkt mit GD zu. Ein Testbild mit Drehung in den Bilddaten kam auf 2.2.6 richtig heraus und auf `main` falsch
  zugeschnitten: Die alte Bibliothek hatte das Bild beim Lesen gedreht, GD tut das nicht. Kein Fehler, nur ein
  falsches Bild – gefunden durch einen gezielten Vergleich beider Fassungen.
- **Eine Klassenkonstante an einem Objekt** (`$date->minimumDate()::ESCAPE`), deren Name anderswo weiterlebt.
- **Eine geänderte Fehlerseite**, die einen Link mit der Anfrage samt Suchwort enthält – aufgefallen dem
  Datenschutztest des Moduls, nicht dem Werkzeug.

Nach diesen Korrekturen laufen alle 69 Tests auf 2.2.6 und auf `main`.

Aus diesem Abschnitt ist Version 0.2 von wt-modultest entstanden. Sie vergleicht die Typen beider Fassungen und
meldet für api4webtrees 1.26.0 jetzt unter anderem:

```
    Types changed since webtrees 2.2.6 in what the module calls (the names still exist): 15 to check
      CHANGED     response()   parameter 2 $code: HttpStatusCode (was int)   (src/ReadActions.php:366, 42 calls)
      CHANGED     Auth::accessLevel()   returns AccessLevel (was int)   (src/MessageActions.php:330, 3 calls)
      CHANGED     ->accessLevel()  [AbstractModule, Auth, ModuleInterface, ...]   returns AccessLevel (was int)   (src/ReadActions.php:524)
      CHANGED     ->facts()  [GedcomRecord]   parameter 3 $access_level: ?AccessLevel (was ?int)   (src/MergeActions.php:235, 35 calls)
      CHANGED     ->sex()  [Individual]   returns Sex (was string)   (src/JsonBuilders.php:82)
      LIBRARY     Intervention\Image\ImageManager   intervention/image is no longer shipped with webtrees   (src/ReadActions.php:46)
```

Das sind die Stellen, an denen die Tests gescheitert waren – einschließlich der beiden Zeilen zu `accessLevel()`,
hinter denen der stille Vergleich steckt. Dass der Vergleich falsch wird, sagt das Werkzeug nicht; es sagt, wo man
hinsehen muss.

Was daraus folgt:

- wt-modultest findet, was am **Namen** hängt: Klassen, Methoden und Konstanten, die es nicht mehr gibt. Und es
  zeigt, wo sich ein **Typ** geändert hat – als Hinweis, nicht als Urteil.
- Was am **Verhalten** hängt, findet nur ein Test, der den Code ausführt. Für ein Modul, das vor
  allem JSON liefert, sagt der Gang durch die Seiten wenig.
- Beides zusammen ist die Prüfung: wt-modultest als schneller erster Blick und nächtliche Wache, eigene Tests gegen
  dasselbe `main` für den Rest. Und ein Bruch ohne Fehlermeldung, wie der Enum-Vergleich, bleibt eine Sache für
  genaues Lesen der webtrees-Commits.
