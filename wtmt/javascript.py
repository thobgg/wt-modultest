"""JavaScript-Vergleich zweier webtrees-Fassungen fuer ein Modul - ohne Browser.

webtrees stellt Modulen JavaScript bereit: globale Bibliotheken (jQuery als $, bootstrap, DataTable, ...) und eigene
Funktionen unter webtrees.*. Faellt davon etwas weg, bricht ein Modul, das sich darauf verlaesst - aber erst im
Browser, und keine PHP-Pruefung sieht es.

Hier wird nachgesehen, was die mitgelieferten Dateien (public/js/*.min.js) beider Fassungen bereitstellen, und im
JavaScript und in den Vorlagen des Moduls gesucht, was es davon benutzt. Wie beim Kernabgleich gilt: Gefunden wird,
was am Namen haengt. Ob ein Aufruf zur Laufzeit wirklich stattfindet, sieht man so nicht.
"""
import os
import re

AUSLASSEN = {"vendor", "node_modules", "tests", "test", "tmp", ".git", ".work", ".cache"}
ENDUNGEN = (".js", ".mjs", ".phtml", ".html", ".twig")

# jQuery: $( ... ), $.ajax, jQuery - nicht \$( in regulaeren Ausdruecken, nicht $name (PHP), nicht this.$emit
JQUERY = re.compile(r"(?<![\w$\\.])\$\s*\(|(?<![\w$\\.])\$\.[A-Za-z_]|\bjQuery\b")
API = re.compile(r"\bwebtrees\.([A-Za-z_]\w*)\s*(\()?")
EIGENE_API = re.compile(r"\bwebtrees\.([A-Za-z_]\w*)\s*=(?!=)")
GLOBAL = re.compile(r"\bwindow\.([A-Za-z_$][\w$]*)\s*=(?!=)")


def bereitgestellt(wt):
    """Was eine webtrees-Fassung im Browser bereitstellt: globale Namen und den Text der Dateien (fuer webtrees.*)."""
    ordner = os.path.join(wt, "public", "js")
    text = ""
    for datei in sorted(os.listdir(ordner)) if os.path.isdir(ordner) else []:
        if datei.endswith(".js"):
            with open(os.path.join(ordner, datei), encoding="utf-8", errors="replace") as f:
                text += f.read() + "\n"
    namen = set(GLOBAL.findall(text))
    return {"globale": namen, "text": text}


def _dateien(modul):
    for ordner, unter, dateien in os.walk(modul):
        unter[:] = sorted(u for u in unter if u not in AUSLASSEN)
        for datei in sorted(dateien):
            if datei.lower().endswith(ENDUNGEN):
                yield os.path.join(ordner, datei)


def _bringt_jquery_mit(modul):
    """Liefert das Modul jQuery selbst mit (eigene Datei oder eingebaut in ein Paket)? Dann braucht es das von
    webtrees nicht."""
    for pfad in _dateien(modul):
        name = os.path.basename(pfad).lower()
        # jquery.js, jquery-3.7.1.min.js, jquery.slim.min.js - aber nicht jquery.irgendeinplugin.js
        if re.match(r"jquery(-\d[\d.]*)?(\.slim)?(\.min)?\.js$", name):
            return True
        if name.endswith(".js"):
            with open(pfad, encoding="utf-8", errors="replace") as f:
                kopf = f.read()
            # So beginnt jQuery selbst, auch in gebuendelter Form
            if "jquery: " in kopf and "fn.init" in kopf:
                return True
    return False


def _name_in(text, name):
    return re.search(r"(?<![\w$])" + re.escape(name) + r"(?![\w$])", text) is not None


def aenderungen(alt, neu, modul):
    """Was das Modul an JavaScript von webtrees benutzt, das `alt` bereitstellt und `neu` nicht mehr."""
    weg_global = {g for g in alt["globale"] - neu["globale"] if not g.startswith("__") and g != "webtrees"}
    jquery_weg = bool({"$", "jQuery"} & weg_global)
    eigenes_jquery = jquery_weg and _bringt_jquery_mit(modul)

    gesehen = {}

    def merken(schluessel, eintrag, datei, zeile):
        if schluessel in gesehen:
            gesehen[schluessel]["anzahl"] += 1
        else:
            gesehen[schluessel] = {**eintrag, "datei": datei, "zeile": zeile, "anzahl": 1}

    texte = {}
    for pfad in _dateien(modul):
        with open(pfad, encoding="utf-8", errors="replace") as f:
            texte[os.path.relpath(pfad, modul)] = f.read()

    # webtrees.*-Namen, die das Modul selbst setzt, sind seine eigenen
    eigene = {n for text in texte.values() for n in EIGENE_API.findall(text)}

    for datei, text in texte.items():
        # Grosse gebuendelte Dateien (Bibliotheken) nicht nach jQuery durchsuchen - nur eigenen Code und Vorlagen
        gebuendelt = datei.endswith(".min.js") or (len(text) > 200_000 and text.count("\n") < len(text) / 2000)
        for nr, zeile in enumerate(text.splitlines(), 1):
            if jquery_weg and not gebuendelt and JQUERY.search(zeile):
                merken("jquery", {"art": "js-global", "name": "$ / jQuery", "weiche": eigenes_jquery}, datei, nr)
            for g in weg_global - {"$", "jQuery"}:
                if _name_in(zeile, g) and not gebuendelt:
                    merken("g:" + g, {"art": "js-global", "name": g, "weiche": False}, datei, nr)
            for name, aufruf in API.findall(zeile):
                if name in eigene:
                    continue
                if _name_in(alt["text"], name) and not _name_in(neu["text"], name):
                    merken("a:" + name, {"art": "js-api", "name": f"webtrees.{name}" + ("()" if aufruf else ""),
                                         "weiche": False}, datei, nr)

    return sorted(gesehen.values(), key=lambda f: (f["art"], f["name"]))
