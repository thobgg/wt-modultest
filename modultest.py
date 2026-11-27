#!/usr/bin/env python3
"""wt-modultest - check a webtrees custom module against a fresh webtrees installation.

    python3 modultest.py path/to/my-module                          # webtrees 2.2.6 and current main
    python3 modultest.py path/to/my-module -w main                  # only current main (2.3.0-dev)
    python3 modultest.py path/to/my-module -w 2.2.6 -w 4f112c8d74…  # a release and one exact commit
    python3 modultest.py path/to/my-module -w main --keep           # leave it running to click around

Needs Python 3.9+, PHP (as webtrees needs it, with pdo_sqlite) and git. Nothing is installed outside this folder,
nothing listens outside 127.0.0.1, your module folder is only read (it is linked into modules_v4/).

Exit code: 0 nothing found in the module, 1 findings in the module, 2 webtrees could not be set up.
"""
import argparse
import json
import os
import subprocess
import sys

from wtmt import instanz as wt_instanz
from wtmt import javascript, pruefung, quelle, vergleich

VERSION = "0.4.1"
HIER = os.path.dirname(os.path.abspath(__file__))


def php_pruefen(php):
    try:
        fassung = subprocess.run([php, "-r", "echo PHP_VERSION;"], capture_output=True, text=True).stdout.strip()
        module = set(subprocess.run([php, "-m"], capture_output=True, text=True).stdout.lower().split())
    except OSError:
        sys.exit(f"PHP not found ('{php}'). Use --php or install PHP.")
    fehlt = [e for e in ("pdo_sqlite", "intl", "mbstring", "gd", "curl", "xml", "zip") if e not in module]
    muss = [e for e in fehlt if e in ("pdo_sqlite", "intl", "mbstring")]
    if muss:
        sys.exit(f"PHP {fassung} lacks the extension(s) {', '.join(muss)} - webtrees cannot run without them.")
    return fassung, fehlt


def bericht(name, hinweis, erg):
    """Ein Abschnitt je webtrees-Fassung. Gibt True zurueck, wenn etwas am Modul gefunden wurde."""
    print(f"\n=== {name} ===")
    if hinweis:
        print(f"    {hinweis}")
    if "abbruch" in erg:
        print(f"  SETUP FAILED: {erg['abbruch']}")
        return False
    gefunden = False

    for modul, m in erg["module"].items():
        print(f"\n  Module {modul}")
        print(f"    loaded by webtrees: {'yes' if m['geladen'] else 'NOT SEEN on any page (check the control panel)'}"
              + ("   - switched on as the site's theme" if erg.get("theme") == modul else ""))
        gefunden |= not m["geladen"]
        kern = m["kern"]
        nach = {g: [f for f in kern["funde"] if f["grund"] == g]
                for g in ("missing", "unknown", "deprecated", "guarded-missing", "guarded-unknown")}
        weichen = nach["guarded-missing"] + nach["guarded-unknown"]
        print(f"    webtrees API used by the module: {kern['geprueft']} references checked, {len(nach['missing'])} missing, "
              f"{len(nach['unknown'])} unknown, {len(nach['deprecated'])} deprecated, {len(weichen)} guarded")
        for marke, liste in (("MISSING   ", nach["missing"]), ("UNKNOWN   ", nach["unknown"]),
                             ("deprecated", nach["deprecated"]), ("guarded   ", weichen)):
            for f in liste:
                mehr = f" and {f['anzahl'] - 1} more" if f.get("anzahl", 1) > 1 else ""
                print(f"      {marke}  {f['name']}   ({f['datei']}:{f['zeile']}{mehr})")
        if nach["unknown"]:
            print("      UNKNOWN: called on an object, and no class in this webtrees, in the module or in PHP has a")
            print("      method or constant of that name.")
        if weichen:
            print("      guarded: not in this webtrees, but the module asks first (method_exists, class_exists, ...).")
        gefunden |= bool(nach["missing"] or nach["unknown"])

        typen = m.get("typen")
        if typen:
            print(f"    Types changed since {erg['verglichen_mit']} in what the module calls (the names still exist): "
                  f"{len(typen)} to check")
            for f in typen:
                wo = f"({f['datei']}:{f['zeile']}" + (f", {f['anzahl']} calls" if f["anzahl"] > 1 else "") + ")"
                weiche = "   guarded" if f["weiche"] else ""
                if f["art"] == "library":
                    print(f"      LIBRARY     {f['name']}   {f['paket']} is no longer shipped with webtrees   {wo}{weiche}")
                else:
                    klassen = f"  [{', '.join(f['klassen'][:3])}{', ...' if len(f['klassen']) > 3 else ''}]" if f.get("klassen") else ""
                    print(f"      CHANGED     {f['name']}{klassen}   {'; '.join(f['was'])}   {wo}{weiche}")
            print("      CHANGED: the call still works by name, but a type it passes or gets back is different. For calls")
            print("      on objects the class in [brackets] is a guess from the method name. These are not counted as")
            print("      findings - check each one.")
        elif typen is not None:
            print(f"    Types changed since {erg['verglichen_mit']} in what the module calls: none")

        skripte = m.get("javascript")
        if skripte:
            print(f"    JavaScript from webtrees the module uses, gone since {erg['verglichen_mit']}: {len(skripte)}")
            for f in skripte:
                wo = f"({f['datei']}:{f['zeile']}" + (f", {f['anzahl']} uses" if f["anzahl"] > 1 else "") + ")"
                if f["weiche"]:
                    print(f"      guarded     {f['name']}   the module ships its own copy   {wo}")
                elif f["art"] == "js-global":
                    print(f"      JS GLOBAL   {f['name']}   no longer provided by webtrees   {wo}")
                else:
                    print(f"      JS API      {f['name']}   no longer in webtrees' JavaScript   {wo}")
            print("      These break in the browser, not in PHP - the page walk does not run JavaScript.")
            gefunden |= any(not f["weiche"] for f in skripte)
        elif skripte is not None:
            print(f"    JavaScript from webtrees the module uses, gone since {erg['verglichen_mit']}: none")

    print(f"\n  Pages visited as guest, member and admin: {erg['seiten']}, failing: {sum(f['anzahl'] for f in erg['fehler'])}"
          + (f"   (stopped at the limit: {erg['nicht_besucht']} more links not followed, see --pages)" if erg.get("nicht_besucht") else ""))
    for f in erg["fehler"]:
        print(f"    [{f['zuordnung']}] HTTP {f['status']}, {f['anzahl']}x ({', '.join(f['rollen'])})")
        print(f"      {f['meldung']}")
        if f["ort"]:
            print(f"      at {f['ort']}")
        print(f"      e.g. {f['beispiel']}")
        for anderes, status in f["gegenprobe"].items():
            wie = "fails there too" if status >= 500 or status == 0 else "works there" if status < 400 else "is not available there"
            print(f"      same page on {anderes}: {wie} (HTTP {status})")
        gefunden |= f["zuordnung"].startswith("module")

    if erg["protokoll"]:
        print(f"\n  PHP error log: {len(erg['protokoll'])} different entries")
        for p in erg["protokoll"][:15]:
            erste = p["text"].split("\n", 1)[0]
            print(f"    [{p['zuordnung']}] {p['anzahl']}x {erste[:260]}")
            gefunden |= p["zuordnung"].startswith("module")
        if len(erg["protokoll"]) > 15:
            print(f"    ... and {len(erg['protokoll']) - 15} more (see --json)")

    for h in erg["hinweise"][:10]:
        print(f"\n  Message shown on a page ({h['rolle']}): {h['text']}")

    wt_funde = [f for f in erg["fehler"] if f["zuordnung"] == "webtrees"]
    if wt_funde:
        print("\n  Note: errors marked [webtrees] occur without the module in the call stack. Check them on an")
        print("  installation without the module before reporting them at https://github.com/fisharebest/webtrees/issues")
    return gefunden


def main():
    p = argparse.ArgumentParser(description="Check a webtrees custom module against a fresh webtrees installation.",
                                epilog="WEBTREES is a release (2.2.6), a branch, tag or full commit id (main), "
                                       "a webtrees ZIP file or a folder with a working webtrees.")
    p.add_argument("module", nargs="+", help="module folder(s), as they would lie in modules_v4/")
    p.add_argument("-w", "--webtrees", action="append", metavar="WEBTREES",
                   help="what to test against; may be given several times (default: 2.2.6 and main)")
    p.add_argument("--repo", default=quelle.REPO, help="git repository for branches and commits (default: fisharebest/webtrees)")
    p.add_argument("--php", default=os.environ.get("PHP", "php"), help="PHP binary (default: php)")
    p.add_argument("--pages", type=int, default=2000,
                   help="upper limit of pages to visit per role (default: 2000, far more than the demo tree has)")
    p.add_argument("--json", metavar="FILE", help="also write the full result as JSON")
    p.add_argument("--version", action="version", version=f"wt-modultest {VERSION}")
    p.add_argument("--keep", action="store_true", help="keep the last installation running until Ctrl+C")
    a = p.parse_args()

    for modul in a.module:
        if not os.path.isfile(os.path.join(modul, "module.php")):
            sys.exit(f"{modul}: no module.php - this is not a webtrees module folder.")
    fassung, fehlt = php_pruefen(a.php)
    print(f"wt-modultest {VERSION} - PHP {fassung}" + (f" (PHP extensions not installed here: {', '.join(fehlt)})" if fehlt else ""))

    cache, arbeit = os.path.join(HIER, ".cache"), os.path.join(HIER, ".work")
    ziele = a.webtrees or ["2.2.6", "main"]
    gesamt, gefunden, abbruch = {}, False, False

    laeufe = []   # (name, hinweis, ergebnis, instanz)
    ordner = {}   # name -> webtrees-Ordner, fuer den Typvergleich
    try:
        for nr, angabe in enumerate(ziele):
            print(f"Preparing and checking {angabe} ...", flush=True)
            inst = None
            try:
                q = quelle.bereitstellen(angabe, cache, a.php, a.repo)
                inst = wt_instanz.Instanz(q.ordner, a.module, os.path.join(arbeit, str(nr)), a.php)
                inst.aufbauen()
                laeufe.append((q.name, q.hinweis, pruefung.alles(inst, a.pages), inst))
                ordner[q.name] = q.ordner
            except (RuntimeError, OSError) as e:
                laeufe.append((angabe, "", {"abbruch": str(e)}, inst))
                abbruch = True

        # Gegenprobe: Jede Seite, die in einer Fassung scheitert, in den anderen gezielt aufrufen. Der Rundgang
        # besucht nicht ueberall dieselben Seiten - ohne das saehe ein alter Fehler wie ein neuer aus.
        for name, _, erg, _ in laeufe:
            for f in erg.get("fehler", []):
                for anderer, _, erg2, inst2 in laeufe:
                    if anderer != name and "abbruch" not in erg2:
                        f["gegenprobe"][anderer] = pruefung.gegenprobe(inst2, f["rolle"], f["rel"])

        # Typvergleich: jede weitere Fassung gegen die zuerst genannte. Was das Modul aufruft, gibt es dort noch -
        # aber liefert oder verlangt es inzwischen etwas anderes?
        gut = [(name, erg) for name, _, erg, _ in laeufe if "abbruch" not in erg]
        if len(gut) > 1:
            erste, _ = gut[0]
            js_erste = javascript.bereitgestellt(ordner[erste])
            for name, erg in gut[1:]:
                js_neu = javascript.bereitgestellt(ordner[name])
                for modul, m in zip(a.module, erg["module"].values()):
                    m["javascript"] = javascript.aenderungen(js_erste, js_neu, modul)
            try:
                sig_erste = vergleich.signaturen(a.php, ordner[erste], cache)
                for name, erg in gut[1:]:
                    sig = vergleich.signaturen(a.php, ordner[name], cache)
                    erg["verglichen_mit"] = erste
                    for m in erg["module"].values():
                        m["typen"] = vergleich.aenderungen(sig_erste, sig, m["kern"])
            except RuntimeError as e:
                print(f"Type comparison skipped: {e}")

        for name, hinweis, erg, _ in laeufe:
            gefunden |= bericht(name, hinweis, erg)
            gesamt[name] = erg

        if a.keep and laeufe and "abbruch" not in laeufe[-1][2]:
            inst = laeufe[-1][3]
            print(f"\nStill running: {inst.basis}  (admin or member / {wt_instanz.PASSWORT})  - Ctrl+C to stop")
            try:
                inst.prozess.wait()
            except KeyboardInterrupt:
                pass
    finally:
        for *_, inst in laeufe:
            if inst:
                inst.abbauen()

    if a.json:
        for erg in gesamt.values():
            for m in erg.get("module", {}).values():
                m["kern"].pop("aufrufe", None)
                m["kern"].pop("fremd", None)
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(gesamt, f, indent=2, ensure_ascii=False)
    offen = sum(len(m.get("typen") or []) for erg in gesamt.values() for m in erg.get("module", {}).values())
    print("\nResult: " + ("findings in the module" if gefunden else "nothing found in the module")
          + (f", {offen} changed type(s) to check" if offen else "")
          + (" - and at least one webtrees could not be set up" if abbruch else ""))
    sys.exit(2 if abbruch else 1 if gefunden else 0)


if __name__ == "__main__":
    main()
