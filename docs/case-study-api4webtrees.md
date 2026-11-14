# Case study: api4webtrees and webtrees 2.3

[Deutsch](beispiel-api4webtrees.md) · **English**

How wt-modultest works, shown on a real module: [api4webtrees](https://github.com/thobgg/api4webtrees), a JSON
interface for apps, about 7,800 lines of PHP. All output below is from real runs on 14 Nov 2026 with api4webtrees
1.26.0 (before) and the corrected state (after, released as 1.27.0).

## 1. Starting point

The module runs on webtrees 2.2.6, has its own tests and was considered "prepared for 2.3": the changed route name
was already handled, and an error reported under 2.3-dev had been fixed. It had not yet been checked against the
current `main`.

## 2. One command

```
python3 modultest.py ../api4webtrees
```

After a good minute, for 2.2.6:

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

and for the current development state:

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

## 3. Reading the report

- **`loaded by webtrees: yes`** – the module is loaded. If it were not, it would say so here, and there would be
  no need to look further.
- **`MISSING`** – the module names a webtrees class, static method or constant that no longer exists on `main`.
  The module was not run for this; the list also covers code that no test and no click reaches. `and 3 more`: the
  same thing occurs three more times in that file.
- **`UNKNOWN`** – a call on an object (`$x->thumbnailNeedsWatermark()`) whose name no class in this webtrees knows
  any more. Two causes here: webtrees removed the method, and webtrees no longer ships the image library
  Intervention Image (`cover()`, `encodeByMediaType()`).
- **`guarded`** – not in this webtrees, but the module asks first (`class_exists`, `method_exists`). That is a
  switch between versions and not a finding. The module had guarded `Fact::sortFacts()` this way before anyone
  checked it against `main`.
- **The page walk finds only one of these places**: the module's settings page. Everything else lies behind JSON
  endpoints that only an app calls. Without the comparison the module would have passed with a single broken
  page – and the apps would have received an error on almost every request.
- **`[module (in the call stack)]`** – the error is thrown in webtrees, but a file of the module caused it (here
  `admin.phtml`, which looks up a route by a class that no longer exists).
- **`[webtrees]`** – "Find duplicates" fails with SQLite, on 2.2.6 just as on `main`, without the module being
  involved. That is not a task for the module and does not count towards the result.
- **`same page on …`** – every failing page is cross-checked on the other version. The settings page works on 2.2.6
  and fails on `main`: a new break. "Find duplicates" fails on both: an old error.

## 4. Since when?

`-w` also takes a single commit. For `I18N::comparator()` the history of `app/I18N.php` names commit `35bbfee753`
of 5 Aug 2026, "Remove deprecated code". Cross-check with the commit before it and the commit itself:

```
python3 modultest.py ../api4webtrees -w e4a78c97aed73cf9c223d29a6184c639c363494f -w 35bbfee75364be4c50636ac6fbfe87f77beb5369
```

Before, `comparator()` is there; after, it is missing: this one commit removed it, together with `sortFacts()`,
for which the module already had a switch. All places at a glance:

| What | Replacement | webtrees commit |
| - | - | - |
| `ImageFactory::thumbnailNeedsWatermark()` | `Auth::needsWatermark($tree, $user)` | `522967a0c7`, 10 Jul 2026 |
| Intervention Image (in `vendor/`) | GD directly | `37fefe8425`, 10 Jul 2026 |
| `I18N::activeLocales()` | `array_keys(I18N::activeLanguages())` | `73cf3b3325`, 22 Jul 2026 |
| `Auth::PRIV_PRIVATE`, `PRIV_USER`, `PRIV_HIDE` | `Enums\AccessLevel::Public`, `Member`, `Hidden` | `e787f3b024`, 30 Jul 2026 |
| `MessageService::CONTACT_METHOD_NONE` | `Enums\ContactMethod::None` | `00df045fbc`, 31 Jul 2026 |
| `I18N::comparator()` | `I18N::compare()` | `35bbfee753`, 5 Aug 2026 |
| `Fact::sortFacts()` | `FactSortService::sort()` | `35bbfee753`, 5 Aug 2026 |
| `RequestHandlers\ControlPanel`, `ModulesAllPage` | `Controllers\ControlPanel`, `ModulesAll` | `58f2f02297`, 5 Aug 2026 |

All of it between 10 July and 5 August. A check against `main` from early July would have shown none of this, one
from mid-August all of it.

By the way: on 2.2.6 the comparison reports `0 deprecated`. The removed functions were not marked `@deprecated` in
the release; there was no advance warning there. The only advance warning is a look at `main`.

## 5. Fixing it so that both versions run

The places moved into one class, `Compat`: the module calls `Compat::…`, and only there does it say what which
webtrees version needs. The next break then hits one file instead of seven.

A removed method:

```php
// before, in five places
$comparator = I18N::comparator();

// after: Compat.php
public static function comparator(): Closure
{
    if (method_exists(I18N::class, 'comparator')) {
        return I18N::comparator();                                             // webtrees 2.2
    }

    return static fn (string $x, string $y): int => I18N::compare($x, $y);     // webtrees 2.3
}
```

A constant that became an enum:

```php
// before
foreach ($person->facts([], false, Auth::PRIV_HIDE, true) as $fact) {

// after
foreach ($person->facts([], false, Compat::hidden(), true) as $fact) {

// Compat.php - HIDDEN = -1, ACCESS_LEVEL = 'Fisharebest\Webtrees\Enums\AccessLevel'
private static function level(int $value): int|BackedEnum
{
    if (enum_exists(self::ACCESS_LEVEL)) {
        return (self::ACCESS_LEVEL)::from($value);     // webtrees 2.3: the enum with the same number
    }

    return $value;                                     // webtrees 2.2: the number
}
```

## 6. Checking again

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

The settings page works again. The switches appear as `guarded` in the report: you can see which old names the
module still carries and can remove once it no longer supports 2.2.

## 7. Staying on it

With [`vorlagen/modultest.yml`](../vorlagen/modultest.yml) in `.github/workflows/` the check runs every night
against that day's `main`. The next break then shows up the day after, with the commit in the report – and not
all at once in a pile of sixteen.

## 8. What the tool did not find

This is the most important section. After the reported places, the module's own tests ran against `main` – and 51
of 69 failed. wt-modultest did not see the causes:

- **A string became an enum.** On `main`, `Individual::sex()` returns `Enums\Sex` instead of `'M'`,
  `RelationIsDescriptor::values()` wants one, and the helpers `response()` and `redirect()` take the status code as
  `Enums\HttpStatusCode` instead of a number. All the names still exist; the error only arises on the call, as a
  `TypeError`.
- **A break without any error.** `$module->accessLevel() >= $user_level` compares two enums on `main`, and PHP
  always answers `false` to that. The list of available modules would have been empty on 2.3 – no error 500, no
  failing test, just an empty answer to the app.
- **A swallowed error.** A `catch (Throwable)` in the module caught the missing image library; the route politely
  answered "no portrait". (wt-modultest now reports this place as `UNKNOWN`.)
- **A replacement that behaves differently.** For the missing image library, the module crops portraits directly
  with GD on `main`. A test image with a rotation in its image data came out right on 2.2.6 and wrongly cropped on
  `main`: the old library had rotated the image on reading, GD does not. No error, just a wrong picture – found
  by deliberately comparing both versions.
- **A class constant on an object** (`$date->minimumDate()::ESCAPE`) whose name lives on elsewhere.
- **A changed error page** containing a link with the request including the search term – noticed by the module's
  privacy test, not by the tool.

After these corrections all 69 tests pass on 2.2.6 and on `main`.

This section led to version 0.2 of wt-modultest. It compares the types of both versions and now reports for
api4webtrees 1.26.0, among others:

```
    Types changed since webtrees 2.2.6 in what the module calls (the names still exist): 15 to check
      CHANGED     response()   parameter 2 $code: HttpStatusCode (was int)   (src/ReadActions.php:366, 42 calls)
      CHANGED     Auth::accessLevel()   returns AccessLevel (was int)   (src/MessageActions.php:330, 3 calls)
      CHANGED     ->accessLevel()  [AbstractModule, Auth, ModuleInterface, ...]   returns AccessLevel (was int)   (src/ReadActions.php:524)
      CHANGED     ->facts()  [GedcomRecord]   parameter 3 $access_level: ?AccessLevel (was ?int)   (src/MergeActions.php:235, 35 calls)
      CHANGED     ->sex()  [Individual]   returns Sex (was string)   (src/JsonBuilders.php:82)
      LIBRARY     Intervention\Image\ImageManager   intervention/image is no longer shipped with webtrees   (src/ReadActions.php:46)
```

These are the places where the tests had failed – including the two lines on `accessLevel()` behind which the
silent comparison hides. The tool does not say that the comparison becomes wrong; it says where to look.

What follows from this:

- wt-modultest finds what depends on the **name**: classes, methods and constants that no longer exist. And it
  shows where a **type** has changed – as a pointer, not as a verdict.
- What depends on the **behaviour** is found only by a test that runs the code. For a module that
  mainly serves JSON, the page walk says little.
- Both together are the check: wt-modultest as a quick first look and nightly watch, your own tests against the
  same `main` for the rest. And a break without an error message, like the enum comparison, remains a matter of
  reading the webtrees commits carefully.
