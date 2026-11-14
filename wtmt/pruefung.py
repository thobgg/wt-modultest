"""Die Pruefungen: Kernabgleich (statisch), Rundgang durch die Seiten, Auswertung des PHP-Protokolls.

Jeder Fund bekommt eine Zuordnung: "module" (die Spur fuehrt in den Modulordner), "webtrees" (der Fehler entsteht
ohne Beteiligung des Moduls - dann ist es eher eine Meldung an webtrees als eine Aufgabe fuer das Modul) oder "unclear".
"""
import html
import json
import os
import re
import subprocess
import urllib.parse

from .instanz import BAUM, AnmeldeFehler, klartext

HIER = os.path.dirname(os.path.abspath(__file__))

# Seiten, die der Rundgang nicht aufruft: Abmelden, Downloads, Netzabfragen - und alles, was nach Aendern klingt.
AUSLASSEN = re.compile(r"logout|delete|remove|export|download|upgrade|backup|clean|merge|reset|-action|fix-level-0|"
                       r"media-file|media-thumbnail|apple-touch-icon|browserconfig|webmanifest|robots", re.I)
# Keine Formulare (action=): die gehen per POST und aendern etwas.
VERWEIS = re.compile(r'(?:href|data-wt-href|data-wt-ajax-url|data-url)="([^"]+)"')


def kernabgleich(php, wt, modul):
    r = subprocess.run([php, os.path.join(HIER, "kernabgleich.php"), wt, modul], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("kernabgleich.php: " + (r.stderr or r.stdout).strip()[-600:])
    return json.loads(r.stdout)


class Rundgang:
    """Klickt sich wie ein Besucher ohne JavaScript durch webtrees: nur GET, nur die eigene Adresse."""

    def __init__(self, instanz, max_seiten=2000, je_muster=2):
        self.instanz, self.max_seiten, self.je_muster = instanz, max_seiten, je_muster
        self.seiten = []      # (rolle, status, url)
        self.fehler = []      # dict(rolle, url, status, meldung, ort, spur)
        self.hinweise = []    # dict(rolle, url, text)
        self.modul_gesehen = set()
        self.uebrig = 0       # gefundene, aber wegen --pages nicht mehr besuchte Verweise

    def _route(self, url):
        teile = urllib.parse.urlsplit(url)
        if teile.netloc != urllib.parse.urlsplit(self.instanz.basis).netloc or not teile.path.endswith("index.php"):
            return None
        return urllib.parse.parse_qs(teile.query).get("route", [None])[0]

    @staticmethod
    def _muster(route, url):
        # /tree/demo/individual/I1/Johann-Beispiel -> /tree/demo/individual/*/*: jede Seitenart nur ein paar Mal.
        teile = ["*" if re.search(r"\d", t) or i > 4 else t for i, t in enumerate(route.split("/"))]
        schluessel = sorted(k for k in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query) if k != "route")
        return "/".join(teile) + "?" + ",".join(schluessel)

    def gehen(self, rolle, start_routen):
        try:
            sitzung = self.instanz.sitzung(None if rolle == "guest" else rolle)
        except AnmeldeFehler as e:
            # Schon die Anmeldung scheitert: Das ist ein Fund, kein Grund abzubrechen.
            self.seiten.append((rolle, e.antwort.status, e.antwort.url))
            fehler = self._fehler(rolle, e.antwort.url, e.antwort)
            if e.antwort.status < 500:
                fehler["meldung"] = f"{e} ({fehler['meldung'][:150]})"
            self.fehler.append(fehler)
            return
        schlange = [sitzung.url(r) for r in start_routen]
        gesehen, muster, zahl = set(schlange), {}, 0
        namen = [self.instanz.modulname(m) for m in self.instanz.module]

        while schlange and zahl < self.max_seiten:
            url = schlange.pop(0)
            antwort = sitzung.holen(url)
            zahl += 1
            self.seiten.append((rolle, antwort.status, url))
            for name in namen:
                if name in urllib.parse.unquote(antwort.text):
                    self.modul_gesehen.add(name)

            if antwort.status >= 500 or antwort.status == 0:
                self.fehler.append(self._fehler(rolle, url, antwort))
                continue
            if "html" not in antwort.art:
                continue
            for box in re.findall(r'(?s)<div[^>]*class="[^"]*alert-danger[^"]*"[^>]*>(.*?)</div>', antwort.text):
                text = klartext(box)[:300]
                # Nur Meldungen, die ein Modul nennen (z. B. "Fatal error in module ...") - der Rest ist webtrees-Alltag.
                marken = namen + [os.path.realpath(m) for m in self.instanz.module]
                if any(m in text for m in marken) and text not in {h["text"] for h in self.hinweise}:
                    self.hinweise.append({"rolle": rolle, "url": url, "text": text})

            # Die Verweise einer Seite in fester Reihenfolge (nach Route), nicht in der, in der webtrees sie gerade
            # ausgibt: Zwei Laeufe sollen dieselben Seiten besuchen.
            neu = []
            for roh in VERWEIS.findall(antwort.text):
                ziel = urllib.parse.urljoin(antwort.url, html.unescape(roh)).split("#")[0]
                route = self._route(ziel)
                if route is None or ziel in gesehen or AUSLASSEN.search(urllib.parse.unquote(ziel)):
                    continue
                gesehen.add(ziel)
                # Seiten des Moduls kommen immer dran und zuerst.
                eigene = any(n in urllib.parse.unquote(ziel) for n in namen)
                neu.append((not eigene, route, ziel))
            vorn = []
            for fremd, route, ziel in sorted(neu):
                m = self._muster(route, ziel)
                if fremd and muster.get(m, 0) >= self.je_muster:
                    continue
                muster[m] = muster.get(m, 0) + 1
                schlange.append(ziel) if fremd else vorn.append(ziel)
            schlange[:0] = vorn
        self.uebrig += len(schlange)

    def _fehler(self, rolle, url, antwort):
        # webtrees zeigt die Ausnahme samt Aufrufspur in <pre class="alert alert-danger">; sonst die ganze Seite nehmen.
        kasten = re.search(r'(?s)<pre[^>]*alert-danger[^>]*>(.*?)</pre>', antwort.text)
        text = klartext(kasten.group(1) if kasten else antwort.text)
        # Im Kasten steht die Meldung (auch mehrzeilig, z. B. SQL) vor der Fundstelle; auf einer ganzen Seite nur die Zeile.
        ort = re.search((r"(?s)(.{3,600}?)" if kasten else r"([^\n]{3,400}?)") + r"\s+((?:…)?/\S+?\.(?:php|phtml)):(\d+)", text)
        meldung = " ".join(ort.group(1).split()) if ort else " ".join(text.split())[:200]
        stelle = f"{ort.group(2)}:{ort.group(3)}" if ort else ""
        if not meldung:
            # Leere Antwort: ein PHP-Fehler, bevor webtrees eine Seite bauen konnte (etwa ein Fehler beim Laden einer
            # Klasse). Der eingebaute Server schreibt ihn in sein Protokoll: "[500]: GET /... - Meldung in Datei on line N"
            meldung, stelle, text = self._aus_serverlog() or ("no response", "", "")
        return {
            "rolle": rolle, "url": url, "rel": url[len(self.instanz.basis):], "status": antwort.status,
            "meldung": meldung, "ort": stelle, "spur": stelle + "\n" + text,
        }

    def _aus_serverlog(self):
        try:
            zeilen = open(self.instanz.serverlog, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            return None
        for zeile in reversed(zeilen[-200:]):
            treffer = re.search(r"\[500\]: \w+ \S+ - (.*?) in (/\S+?\.(?:php|phtml))(?: on line |:)(\d+)", zeile)
            if treffer:
                return treffer.group(1).strip(), f"{treffer.group(2)}:{treffer.group(3)}", zeile
        return None


def protokoll(pfad):
    """Eintraege aus dem PHP-Fehlerprotokoll, gleiche zusammengefasst: [(anzahl, text)]"""
    if not os.path.isfile(pfad):
        return []
    zahl, eintrag = {}, None
    for zeile in open(pfad, encoding="utf-8", errors="replace"):
        neu = re.match(r"\[[^\]]+\] (.*)", zeile.rstrip())
        if neu:
            eintrag = neu.group(1)
            zahl[eintrag] = zahl.get(eintrag, 0) + 1
        elif eintrag is not None and len(eintrag) < 4000:
            # Folgezeilen (Aufrufspur) gehoeren zum Eintrag davor.
            zahl[eintrag + "\n" + zeile.rstrip()] = zahl.pop(eintrag)
            eintrag = eintrag + "\n" + zeile.rstrip()
    return sorted(((n, t) for t, n in zahl.items()), key=lambda x: -x[0])


def zuordnung(text, instanz):
    """Wessen Fehler? Die erste Fundstelle entscheidet, die Spur danach nur, wenn sie ins Modul fuehrt."""
    marken = []
    for modul in instanz.module:
        marken += [os.path.realpath(modul), "modules_v4/" + os.path.basename(os.path.normpath(modul))]
    erste, *spur = text.split("\n")
    if any(m in erste for m in marken):
        return "module"
    # Ein Modul mit Middleware steht in JEDER Aufrufspur, weil es die Anfrage nur durchreicht (->handle()).
    # Das zaehlt nicht - sonst gaelte jeder Fehler von webtrees als Fehler des Moduls.
    if any(m in z for z in spur for m in marken if not re.search(r"->(handle|process)\(\)\s*$", z)):
        return "module (in the call stack)"
    return "webtrees" if re.search(r"\.(php|phtml)", text) else "unclear"


def kurz(text, instanz):
    """Pfade der Arbeitskopie kuerzen, damit der Bericht lesbar und weitergebbar ist."""
    for modul in instanz.module:
        text = text.replace(os.path.realpath(modul), os.path.basename(os.path.normpath(modul)))
    return text.replace(instanz.wt, "").replace(os.path.realpath(instanz.wt), "")


def alles(instanz, max_seiten=2000):
    """Alle Pruefungen fuer eine aufgebaute Instanz. Ergebnis als dict fuer Bericht und JSON."""
    ergebnis = {"module": {}, "seiten": 0, "fehler": [], "protokoll": [], "hinweise": []}

    for modul in instanz.module:
        ergebnis["module"][instanz.modulname(modul)] = {"kern": kernabgleich(instanz.php, instanz.wt, modul)}

    gang = Rundgang(instanz, max_seiten)
    start = [f"/tree/{BAUM}", f"/tree/{BAUM}/individual/I3", f"/tree/{BAUM}/family/F1", f"/tree/{BAUM}/source/S1"]
    gang.gehen("guest", start)
    gang.gehen("member", start + ["/my-account/" + BAUM])
    gang.gehen("admin", start + ["/admin/control-panel", "/admin/modules", "/admin/trees/manage/" + BAUM])

    for name in ergebnis["module"]:
        ergebnis["module"][name]["geladen"] = name in gang.modul_gesehen
    ergebnis["theme"] = instanz.theme
    ergebnis["seiten"] = len(gang.seiten)
    ergebnis["nicht_besucht"] = gang.uebrig
    ergebnis["hinweise"] = [{**h, "text": kurz(h["text"], instanz)} for h in gang.hinweise]

    # Gleiche Fehler zusammenfassen: eine Meldung, wie oft, eine Beispielseite.
    gruppen = {}
    for f in gang.fehler:
        g = gruppen.setdefault((f["meldung"], f["ort"]), {**f, "anzahl": 0, "rollen": set()})
        g["anzahl"] += 1
        g["rollen"].add(f["rolle"])
    for g in gruppen.values():
        ergebnis["fehler"].append({
            "meldung": kurz(g["meldung"], instanz), "ort": kurz(g["ort"], instanz), "status": g["status"],
            "anzahl": g["anzahl"], "rollen": sorted(g["rollen"]), "beispiel": g["url"],
            "rel": g["rel"], "rolle": g["rolle"], "gegenprobe": {},
            "zuordnung": zuordnung(g["ort"] + "\n" + g["spur"], instanz),
        })

    for anzahl, text in protokoll(instanz.fehlerlog):
        ergebnis["protokoll"].append({"anzahl": anzahl, "text": kurz(text, instanz)[:1500],
                                      "zuordnung": zuordnung(text, instanz)})
    return ergebnis


def gegenprobe(instanz, rolle, rel):
    """Dieselbe Seite in einer anderen webtrees-Fassung aufrufen: Scheitert sie dort auch? Ergebnis: HTTP-Status."""
    try:
        return instanz.sitzung(None if rolle == "guest" else rolle).holen(instanz.basis + rel).status
    except AnmeldeFehler as e:
        # Dort geht schon die Anmeldung nicht: Die Seite ist fuer diese Rolle nicht erreichbar.
        return e.antwort.status if e.antwort.status >= 500 else 0
