# Changelog

## 0.4.1 – 2026-11-27

- A class from a library that webtrees no longer ships is listed once, not once for every package that shares its
  namespace (for example `Illuminate\Support\Collection`).
- The self-test also runs every night against the then current webtrees `main`, so a change there that breaks the
  tool itself shows up within a day.

## 0.4.0 – 2026-11-14

- **New: JavaScript.** webtrees provides JavaScript to modules: libraries as globals (jQuery as `$`, `bootstrap`,
  `DataTable`, ...) and its own functions under `webtrees.*`. The tool now compares what both webtrees versions
  provide and searches the module's JavaScript and templates for what it uses. `JS GLOBAL` marks a global that is
  gone (for example jQuery, which webtrees `main` no longer ships), `JS API` a `webtrees.*` function that is gone.
  These break only in the browser, so neither the PHP checks nor the page walk could see them. A module that ships
  its own jQuery is shown as `guarded`. No browser is needed; as with PHP, only names are checked.

## 0.3.0 – 2026-11-14

Tried on seven widely used modules; three things the tool got wrong are fixed. Worth running again if you tried an
earlier version.

- **Themes are switched on.** A theme module was linked but webtrees kept its own theme, so the page walk never
  saw the theme's pages and reported nothing. Now a theme is set as the site's theme before the walk.
- **A module that breaks the login no longer stops the run.** It is reported as a failing page like any other,
  with the PHP error that caused it (also when webtrees could not even show an error page).
- **Version switches are recognised more precisely.** A finding counts as `guarded` only if it sits in a branch
  that asks first (`if (method_exists(...))`, `if (version_compare(Webtrees::VERSION, ...))`, the code after such
  a branch returns, or a `?:` expression). Before, any check anywhere in the same function was enough, which hid
  real findings. `version_compare()` is recognised as a check. A plain `use` line no longer decides anything.

## 0.2.0 – 2026-11-14

Worth running again if you tried 0.1.0 (`git pull`): this version reports things 0.1.0 could not see.

- **New: type comparison between two webtrees versions.** For everything the module calls, the signatures of both
  versions are compared. `CHANGED` marks a method or function that still exists but returns or takes a different
  type (for example `Individual::sex()` returning an enum instead of a string). `LIBRARY` marks a class from a
  library that webtrees no longer ships. 0.1.0 only checked whether a name exists; a module with such changes
  could pass there and still fail on every page.
- Only parameters the module really passes are considered. A changed optional parameter it never uses is not
  reported.
- `--version`.
- A self-test runs on GitHub with PHP 8.3 and 8.4 on every push.

These `CHANGED` lines are pointers and do not change the exit code.

## 0.1.0 – 2026-11-14

First version: fetches a webtrees release or a git state, sets it up with SQLite, links the module, compares the
webtrees classes, static methods and constants the module names (`MISSING`, `UNKNOWN`, `guarded`, `deprecated`),
walks through all reachable pages as guest, member and administrator, and cross-checks every failing page on the
other webtrees version.
