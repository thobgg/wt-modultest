"""Eine frische webtrees-Installation: SQLite, `php -S` nur auf 127.0.0.1, Demobaum, Konten, die Module eingehaengt.

Die Einrichtung laeuft wie bei einem Menschen: Einrichtungsassistent per POST, danach die webtrees-Kommandozeile.
"""
import http.cookiejar
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

HIER = os.path.dirname(os.path.abspath(__file__))
PASSWORT = "modultest-passwort-1"
BAUM = "demo"

# php -S kennt keine .htaccess: data/ und Punkt-Dateien sperren.
ROUTER = r"""<?php
$pfad = rawurldecode((string) parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH));
foreach (explode('/', str_replace('\\', '/', $pfad)) as $teil) {
    if (strtolower(rtrim($teil, ' .')) === 'data' || ($teil !== '' && $teil[0] === '.')) { http_response_code(403); return true; }
}
return false;
"""


class Antwort:
    def __init__(self, status, text, url, art):
        self.status, self.text, self.url, self.art = status, text, url, art


class AnmeldeFehler(RuntimeError):
    """Die Anmeldung ging nicht - meist, weil schon die Anmeldeseite scheitert. `antwort` ist diese Seite."""

    def __init__(self, text, antwort):
        super().__init__(text)
        self.antwort = antwort


class Sitzung:
    """Ein Browser ohne JavaScript: Cookies, folgt Umleitungen."""

    def __init__(self, basis):
        self.basis = basis
        self.oeffner = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def url(self, route, **params):
        return self.basis + "index.php?" + urllib.parse.urlencode({"route": route, **params})

    def holen(self, url, daten=None):
        req = urllib.request.Request(url, data=urllib.parse.urlencode(daten).encode() if daten else None)
        try:
            with self.oeffner.open(req, timeout=120) as r:
                return Antwort(r.status, r.read().decode("utf-8", "replace"), r.geturl(), r.headers.get("Content-Type", ""))
        except urllib.error.HTTPError as e:
            return Antwort(e.code, e.read().decode("utf-8", "replace"), url, e.headers.get("Content-Type", ""))
        except OSError as e:
            return Antwort(0, str(e), url, "")

    def anmelden(self, benutzer):
        seite = self.holen(self.url("/login"))
        csrf = re.search(r'name="_?csrf"[^>]*(?:content|value)="([^"]+)"', seite.text)
        if not csrf:
            raise AnmeldeFehler("the login page does not work", seite)
        self.holen(self.url("/login"), {"_csrf": csrf.group(1), "username": benutzer, "password": PASSWORT})
        start = self.holen(self.url("/tree/" + BAUM))
        if "/logout" not in urllib.parse.unquote(start.text):
            raise AnmeldeFehler(f"login as {benutzer} failed", start)
        return self


class Instanz:
    def __init__(self, quelle_ordner, module, arbeit, php="php"):
        self.quelle, self.module, self.php = os.path.abspath(quelle_ordner), [os.path.abspath(m) for m in module], php
        self.arbeit = arbeit = os.path.abspath(arbeit)
        self.wt = os.path.join(arbeit, "webtrees")
        self.fehlerlog = os.path.join(arbeit, "php-errors.log")
        self.serverlog = os.path.join(arbeit, "server.log")
        self.prozess = None
        self.port = 0
        self.theme = None

    @property
    def basis(self):
        return f"http://127.0.0.1:{self.port}/"

    def modulname(self, modul):
        """So nennt webtrees ein Zusatzmodul: der Ordnername in Unterstrichen."""
        return "_" + os.path.basename(os.path.normpath(modul)) + "_"

    def kommando(self, *args):
        r = subprocess.run([self.php, "index.php", "--no-interaction", *args], cwd=self.wt, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"webtrees {' '.join(args)}: {(r.stdout + r.stderr).strip()[-600:]}")
        return r.stdout

    def aufbauen(self, port=0):
        shutil.rmtree(self.arbeit, ignore_errors=True)
        os.makedirs(self.arbeit)
        shutil.copytree(self.quelle, self.wt, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "node_modules", "tests", "modules_v4"))
        os.makedirs(os.path.join(self.wt, "modules_v4"), exist_ok=True)
        for modul in self.module:
            os.symlink(os.path.abspath(modul), os.path.join(self.wt, "modules_v4", os.path.basename(os.path.normpath(modul))))
        router = os.path.join(self.arbeit, "router.php")
        open(router, "w").write(ROUTER)

        if not port:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
        self.port = port
        self.prozess = subprocess.Popen(
            [self.php, "-d", "display_errors=0", "-d", "log_errors=1", "-d", "error_reporting=-1",
             "-d", f"error_log={self.fehlerlog}", "-S", f"127.0.0.1:{port}", "-t", self.wt, router],
            cwd=self.wt, stdout=open(self.serverlog, "ab"), stderr=subprocess.STDOUT)
        self._warten()

        # Einrichtungsassistent, letzter Schritt. webtrees 2.3 verlangt eine base_url, 2.2 nimmt sie ebenfalls.
        felder = {
            "lang": "en-US", "tblpfx": "wt_", "baseurl": self.basis.rstrip("/"), "dbtype": "sqlite", "dbhost": "",
            "dbport": "", "dbuser": "", "dbpass": "", "dbname": "webtrees", "wtname": "Admin", "wtuser": "admin",
            "wtpass": PASSWORT, "wtemail": "admin@example.invalid", "step": "6",
        }
        antwort = Sitzung(self.basis).holen(self.basis + "index.php", felder)
        if not os.path.isfile(os.path.join(self.wt, "data", "config.ini.php")):
            raise RuntimeError("setup wizard failed: " + (klartext(antwort.text)[:600] or f"HTTP {antwort.status}"))

        self.kommando("site-setting", "USE_REGISTRATION_MODULE", "0")
        # Keine Versionsabfrage bei webtrees.net waehrend des Tests.
        self.kommando("site-setting", "LATEST_WT_VERSION_TIMESTAMP", "9999999999")
        self.kommando("tree", BAUM, "--create", "--title=Demo tree")
        self.kommando("tree-import", BAUM, os.path.join(HIER, "demo.ged"))
        self.kommando("user-setting", "admin", "auto_accept", "1")
        self.kommando("user", "member", "--create", "--real-name=Member", "--email=member@example.invalid",
                      f"--password={PASSWORT}")
        self.kommando("user-setting", "member", "verified", "1")
        self.kommando("user-setting", "member", "verified_by_admin", "1")
        self.kommando("user-tree-setting", "member", BAUM, "canedit", "access")

        # Ein Theme wirkt nur, wenn es eingeschaltet ist - sonst liefe der Rundgang im Standard-Theme daran vorbei.
        self.theme = next((self.modulname(m) for m in self.module if self._ist_theme(m)), None)
        if self.theme:
            self.kommando("site-setting", "THEME_DIR", self.theme)
        return self

    @staticmethod
    def _ist_theme(modul):
        for ordner, unter, dateien in os.walk(modul):
            unter[:] = [u for u in unter if u not in ("vendor", "node_modules", "resources", "tests", ".git")]
            for datei in dateien:
                if datei.endswith(".php"):
                    with open(os.path.join(ordner, datei), encoding="utf-8", errors="replace") as f:
                        # Die Klasse des Moduls muss das Theme sein - eine blosse Erwaehnung reicht nicht.
                        # Auch geerbt: class X extends MinimalTheme (anonyme Klassen in module.php eingeschlossen).
                        if re.search(r"\bimplements\b[^{]*\bModuleThemeInterface\b|\bextends\s+\\?(?:\w+\\)*\w*Theme\b", f.read()):
                            return True
        return False

    def _warten(self):
        ende = time.time() + 20
        while time.time() < ende:
            try:
                urllib.request.urlopen(self.basis + "public/css/webtrees.min.css", timeout=2).read(1)
                return
            except OSError:
                if self.prozess.poll() is not None:
                    break
                time.sleep(0.2)
        raise RuntimeError(f"php -S does not start, see {self.serverlog}")

    def abbauen(self):
        if self.prozess:
            self.prozess.terminate()
            try:
                self.prozess.wait(5)
            except subprocess.TimeoutExpired:
                self.prozess.kill()

    def sitzung(self, benutzer=None):
        s = Sitzung(self.basis)
        return s.anmelden(benutzer) if benutzer else s


def klartext(html):
    html = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", "\n", html)
    for von, nach in (("&gt;", ">"), ("&lt;", "<"), ("&quot;", '"'), ("&#039;", "'"), ("&amp;", "&")):
        text = text.replace(von, nach)
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t]+", " ", text)).strip()
