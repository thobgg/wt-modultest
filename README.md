# wt-modultest

**English** · [Deutsch](README.de.md)

Checks a [webtrees](https://webtrees.net/) custom module against a fresh webtrees installation – a release such as
2.2.6, or the current development state (`main`, 2.3.0-dev) at an exact commit. One command, about half a minute
per webtrees version, nothing to configure.

It is meant for module authors who want to know **early** what the next webtrees will change for their module,
instead of finding out on the day it is released.

An early version: tried on nine modules so far, on Linux. What changed between versions: [CHANGELOG](CHANGELOG.md).

## Quick start

```
git clone https://github.com/thobgg/wt-modultest
cd wt-modultest
python3 modultest.py /path/to/my-module
```

`/path/to/my-module` is the folder that contains your `module.php` – the one you would copy into `modules_v4/`.
Nothing is installed and nothing is written outside the `wt-modultest` folder; your module folder is only read.

The first run downloads webtrees 2.2.6 and the current `main` (about 250 MB into `.cache/`) and takes
one to a few minutes, depending on your connection. After that a run takes about a minute.

**You need** Python 3.9 or newer, git, and PHP as webtrees needs it (8.3 or newer).

- Debian/Ubuntu: `sudo apt install git python3 php-cli php-sqlite3 php-intl php-mbstring php-gd php-curl php-xml php-zip`
- macOS: `brew install git python php`
- Windows: use [WSL](https://learn.microsoft.com/windows/wsl/install) and the Debian/Ubuntu line. It has not been
  tried on Windows itself, and linking the module folder needs special rights there.

Composer is fetched into `.cache/` if it is not installed.

## Reading the report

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


| In the report | Means | What to do |
| - | - | - |
| `loaded by webtrees: yes` | webtrees found and started the module | – |
| `MISSING` | a webtrees class, static method or constant your code names does not exist in this webtrees | replace it; the line shows file and line |
| `UNKNOWN` | a method called on an object that no class in this webtrees has any more | find out what replaced it |
| `CHANGED` | the name still exists, but returns or takes a different type than in the other webtrees | look at each call: does your code still work with the new type? |
| `LIBRARY` | a class from a library webtrees no longer ships | do without it or bring it along |
| `guarded` | not in this webtrees, but your code asks first (`method_exists`, `class_exists`) | nothing – this is how a module supports two versions |
| `JS GLOBAL` | a JavaScript library webtrees no longer provides, e.g. jQuery (`$`) | ship it yourself or rewrite those lines; breaks only in the browser |
| `JS API` | a `webtrees.*` JavaScript function that is gone | use its replacement |
| `deprecated` | webtrees marks it as going away | plan the replacement |
| `[module]` | a page failed inside your module | fix it; message and place are shown |
| `[module (in the call stack)]` | a page failed in webtrees, but your module called it | usually a changed webtrees call in your code |
| `[webtrees]` | a page failed without your module being involved | not your problem; see the note in the report |
| `same page on …: works there` | the failing page works on the other webtrees | a new break |
| `same page on …: fails there too` | the page fails on both | an old error, not caused by the new version |

`MISSING`, `UNKNOWN`, `JS GLOBAL`, `JS API` and failing pages marked `[module…]` count as findings (exit code 1). `CHANGED` and `LIBRARY`
are pointers: they tell you where to look.

A worked example on a real module, with everything the tool found and what it missed:
[case study api4webtrees](docs/case-study-api4webtrees.md).

## What it does, step by step

1. **Gets webtrees** – a release ZIP, or a branch/tag/commit from git plus `composer install`. No JavaScript build
   is needed; the built files are in the webtrees repository. Everything is cached in `.cache/`.
2. **Sets it up** like a person would (a theme module is switched on as the site's theme): setup wizard, SQLite, a small invented demo tree, the accounts `admin` and
   `member`. PHP's built-in server, on 127.0.0.1 only.
3. **Links your module** into `modules_v4/` (several modules are possible, e.g. a module and the one it depends on).
   Your folder is only read.
4. **Compares the module's code with this webtrees**: every webtrees class, static method and constant the module
   refers to is looked up. Missing ones are listed with file and line (`MISSING`) – without running the module.
   Calls on objects whose name no class knows any more are listed as `UNKNOWN`. Where the module asks first
   (`method_exists`, `class_exists`), it is a switch between versions (`guarded`), not a finding. What webtrees
   marks `@deprecated` is listed too.
5. **Walks through all pages it can reach** as guest, member and administrator (GET only, no forms; each kind of
   page with a couple of examples) – including the pages of the
   module – and reports every page that fails, with the message and where it was thrown.
6. **Reads the PHP error log** (warnings, deprecations).
7. **Compares the types between the two webtrees versions**, for everything the module calls: a method that now
   returns an enum instead of a string, a parameter that wants one (`CHANGED`), a library webtrees no longer ships
   (`LIBRARY`). The names still exist, so nothing else would notice before the code runs. Only what the module
   really passes counts: a changed optional parameter it never uses is not reported.
8. **Compares the JavaScript webtrees provides** (globals such as jQuery, functions under `webtrees.*`) between
   the two versions and finds what the module uses of it (`JS GLOBAL`, `JS API`) – in its scripts and templates,
   without a browser.
9. **Cross-checks every failing page on the other webtrees version.** The report says whether the same page fails
   there too – so an old error is never mistaken for a new one. Pages are visited in a fixed order; two runs on
   the same state give the same result.

Each finding is marked `[module]`, `[module (in the call stack)]` or `[webtrees]`. The last kind happens without
the module being involved; that is not the module's fault and may be worth a report to webtrees – after checking
it on an installation without the module.

## Usage

```
python3 modultest.py MODULE [MODULE ...] [-w WEBTREES] [--keep] [--json FILE] [--pages N] [--php PHP] [--repo URL]
```

| `-w` | tests against |
| - | - |
| `2.2.6` | that release |
| `main` | the current development state; the report names the commit and its date |
| a 40-digit commit id | exactly that commit – use it to find out since when something breaks |
| `some.zip` / a folder | your own webtrees ZIP or working installation |

Without `-w`: 2.2.6 and `main`. `--keep` leaves the last installation running so you can click around
(address and password are printed). `--repo` tests against a fork.

Exit code 0: nothing found in the module, 1: findings in the module, 2: webtrees could not be set up.

**Every night, automatically:** copy [`vorlagen/modultest.yml`](vorlagen/modultest.yml) to `.github/workflows/`
of your module. GitHub then runs the check against the current `main` each night and tells you when it starts failing.

## What it cannot do

- Types are compared by signature, not by following the code. `CHANGED` says that a call gets or passes a different
  type now; whether that breaks depends on what the module does with it. A comparison of two enums that is silently
  always false looks the same as a harmless change.
- Calls on objects (`$tree->something()`) cannot be tied to a class. The class named in the report is a guess from
  the method name; very common names (`->get()`, `->name()`) are left out.
- The type comparison needs two versions in one run (the default). With a single `-w` there is nothing to compare.
- A module that mainly serves JSON to an app has few pages to walk through. There the code comparison does the
  work, and the rest shows only in your own tests.
- No JavaScript runs. What webtrees provides to JavaScript is compared by name (see above); an error that only
  shows when the code runs in a browser is not found.
- Forms are not submitted, nothing is edited. What your module does on POST needs your own tests.
- The test database is SQLite. Errors that only occur on MySQL or PostgreSQL stay hidden, and a few webtrees pages
  fail on SQLite on their own (marked `[webtrees]`).

## What it is not

Not a verdict on webtrees and not a compatibility list of other people's modules. A development branch is allowed
to change; this tool only tells a module author what changed for *their* module, and when.

webtrees is written by Greg Roach and the webtrees team. This tool is not part of webtrees.

## FAQ

**Does it run on Windows or macOS?**
It has only been tried on Linux, locally and on GitHub's Ubuntu machines. macOS and Windows (including WSL) have
not been tried; reports are welcome.

**Does it run my JavaScript?**
No. It compares what webtrees provides to JavaScript (globals such as jQuery, functions under `webtrees.*`) with the
names your scripts and templates use. An error that only shows when the code runs in a browser is not found.

**What about MySQL or PostgreSQL?**
The test installation uses SQLite. Errors that only occur with another database stay hidden.

**Does it tell me what a renamed class is called now?**
No. It reports that the old name is missing, with file and line. The new name is in the webtrees source; many
request handlers, for example, moved from `Http\RequestHandlers` to `Http\Controllers` on `main`.

**Can there be false alarms?**
Yes. `CHANGED` is a pointer, not a verdict: whether a changed type breaks depends on what your code does with it.
For calls on objects the class is guessed from the method name. Whether a version switch is recognised as
`guarded` depends on patterns such as `method_exists()`, `class_exists()` and `version_compare()`.

**Is it safe? Does it send anything anywhere?**
It downloads webtrees from GitHub (and, for a git state, its libraries via Composer), sets it up in `.work/` with
invented test data and starts PHP's built-in server on 127.0.0.1 only. Your module's code runs inside that test
installation, as it would in webtrees. Your module folder is only read; nothing about it is sent anywhere.

**Can it create the `conflict` entry for the custom module list?**
Not by itself. With `--json FILE` it writes the full result in a machine-readable form, which other tools can build
on.

**Can GitHub run it automatically?**
[`vorlagen/modultest.yml`](vorlagen/modultest.yml) is a template for a nightly run. The same steps run every night
in this repository's own self-test; in a module's repository the template has not been tried yet.

**My module needs another module. What now?**
Give both folders, and both are linked into `modules_v4/`:
`python3 modultest.py path/to/my-module path/to/other-module`

## Licence

GPL-3.0-or-later, like webtrees. See [LICENSE](LICENSE).
