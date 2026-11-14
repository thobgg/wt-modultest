# Changelog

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
