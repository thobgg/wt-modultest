"""webtrees bereitstellen: eine Release-ZIP, ein Stand aus Git (Zweig oder Commit) oder ein vorhandener Ordner.

Ergebnis ist immer ein lauffaehiger Ordner (mit vendor/) im Cache, dazu eine Bezeichnung fuer den Bericht.
Ein Git-Stand braucht keinen JS-Build - die gebauten Dateien liegen im webtrees-Repo -, nur `composer install`.
"""
import hashlib
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile

REPO = "https://github.com/fisharebest/webtrees.git"

# Bekannte Releases. Unbekannte werden geladen und ihre Pruefsumme im Bericht genannt.
PRUEFSUMMEN = {
    "2.2.6": "c6b82f0269733b71de1a160a93eb32029e3467674e9bbfe3956d46a8bb04f925",
}


class Quelle:
    def __init__(self, ordner, name, hinweis=""):
        self.ordner, self.name, self.hinweis = ordner, name, hinweis


def _run(befehl, cwd=None):
    r = subprocess.run(befehl, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(befehl)}: {(r.stderr or r.stdout).strip()[-800:]}")
    return r.stdout.strip()


def _sha256(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _laden(url, ziel):
    urllib.request.urlretrieve(url, ziel + ".tmp")
    os.replace(ziel + ".tmp", ziel)


def _auspacken(zip_pfad, ziel):
    """ZIP mit einem Ordner webtrees/ darin nach `ziel` auspacken."""
    tmp = ziel + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(zip_pfad) as z:
        z.extractall(tmp)
    innen = os.path.join(tmp, "webtrees")
    if not os.path.isfile(os.path.join(innen, "index.php")):
        raise RuntimeError(f"{zip_pfad}: no webtrees/ folder inside")
    os.replace(innen, ziel)
    shutil.rmtree(tmp, ignore_errors=True)


def _composer(cache, php):
    """Composer: der aus $COMPOSER oder dem Pfad, sonst composer.phar in den Cache laden (Pruefsumme von getcomposer.org)."""
    eigener = os.environ.get("COMPOSER_BIN") or shutil.which("composer")
    if eigener:
        return [eigener]
    phar = os.path.join(cache, "composer.phar")
    if not os.path.isfile(phar):
        basis = "https://getcomposer.org/download/latest-stable/composer.phar"
        _laden(basis, phar)
        soll = urllib.request.urlopen(basis + ".sha256", timeout=60).read().decode().split()[0]
        if _sha256(phar) != soll:
            os.remove(phar)
            raise RuntimeError("composer.phar: checksum mismatch")
    return [php, phar]


def _release(fassung, cache):
    ziel = os.path.join(cache, f"webtrees-{fassung}")
    hinweis = ""
    if not os.path.isdir(ziel):
        zip_pfad = os.path.join(cache, f"webtrees-{fassung}.zip")
        if not os.path.isfile(zip_pfad):
            _laden(f"https://github.com/fisharebest/webtrees/releases/download/{fassung}/webtrees-{fassung}.zip", zip_pfad)
        ist = _sha256(zip_pfad)
        soll = PRUEFSUMMEN.get(fassung)
        if soll and ist != soll:
            os.remove(zip_pfad)
            raise RuntimeError(f"webtrees-{fassung}.zip: checksum mismatch ({ist})")
        if not soll:
            hinweis = f"sha256 {ist} (not in the list of known releases)"
        _auspacken(zip_pfad, ziel)
    return Quelle(ziel, f"webtrees {fassung}", hinweis)


def _git(ref, repo, cache, php):
    """Zweig, Tag oder Commit. Der Cache haengt am Commit - ein Zweig wird also bei jedem Lauf neu aufgeloest."""
    if re.fullmatch(r"[0-9a-f]{40}", ref):
        sha = ref
    else:
        zeilen = _run(["git", "ls-remote", repo, ref, f"refs/heads/{ref}", f"refs/tags/{ref}"]).splitlines()
        if not zeilen:
            raise RuntimeError(f"{repo}: no branch, tag or full commit id '{ref}'")
        sha = zeilen[0].split()[0]
    kennung = hashlib.sha256(repo.encode()).hexdigest()[:8] if repo != REPO else "webtrees"
    ziel = os.path.join(cache, f"{kennung}-{sha[:12]}")
    if not os.path.isdir(ziel):
        tmp = ziel + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        _run(["git", "init", "-q"], tmp)
        _run(["git", "fetch", "-q", "--depth", "1", repo, sha], tmp)
        _run(["git", "checkout", "-q", "FETCH_HEAD"], tmp)
        datum = _run(["git", "log", "-1", "--format=%cd", "--date=short"], tmp)
        # Die Plattform-Pruefung bleibt webtrees ueberlassen (Einrichtungsassistent) - hier wird nur installiert.
        _run(_composer(cache, php) + ["install", "--no-dev", "--no-interaction", "--no-progress",
                                      "--ignore-platform-reqs"], tmp)
        shutil.rmtree(os.path.join(tmp, ".git"), ignore_errors=True)
        open(os.path.join(tmp, ".wt-modultest"), "w").write(datum)
        os.replace(tmp, ziel)
    datum = open(os.path.join(ziel, ".wt-modultest")).read().strip()
    name = f"webtrees {ref}@{sha[:10]} ({datum})" if ref != sha else f"webtrees {sha[:10]} ({datum})"
    hinweis = "" if ref == sha else f"'{ref}' looked up just now: this is its newest commit"
    return Quelle(ziel, name, hinweis + ("" if repo == REPO else f"; from {repo}"))


def bereitstellen(angabe, cache, php="php", repo=REPO):
    """`angabe`: 2.2.6 | main | <Zweig/Tag/Commit> | pfad/zu/webtrees.zip | pfad/zu/webtrees-ordner"""
    os.makedirs(cache, exist_ok=True)
    if os.path.isdir(angabe):
        if not os.path.isfile(os.path.join(angabe, "vendor", "autoload.php")):
            raise RuntimeError(f"{angabe}: no vendor/autoload.php - run 'composer install' there first")
        return Quelle(os.path.abspath(angabe), f"webtrees in {angabe}")
    if os.path.isfile(angabe) and angabe.lower().endswith(".zip"):
        ziel = os.path.join(cache, "zip-" + _sha256(angabe)[:12])
        if not os.path.isdir(ziel):
            _auspacken(angabe, ziel)
        return Quelle(ziel, f"webtrees from {os.path.basename(angabe)}")
    if re.fullmatch(r"\d+\.\d+\.\d+", angabe):
        return _release(angabe, cache)
    return _git(angabe, repo, cache, php)

