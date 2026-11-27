"""Typvergleich zweier webtrees-Fassungen fuer ein Modul: Was das Modul aufruft, gibt es noch - aber mit anderen Typen.

Der Kernabgleich sieht nur, ob es einen Namen gibt. Liefert eine Methode ab der neuen Fassung ein Enum statt einer
Zeichenkette oder verlangt sie eines, scheitert der Aufruf erst zur Laufzeit (oder ein Vergleich wird still falsch).
Hier werden die Signaturen beider Fassungen nebeneinandergelegt, aber nur fuer das, was das Modul wirklich aufruft.
"""
import hashlib
import json
import os
import subprocess

HIER = os.path.dirname(os.path.abspath(__file__))
KERN = "fisharebest\\webtrees\\"

# Aufrufe an Objekten lassen sich keiner Klasse zuordnen. Traegt ein Methodenname in mehr Klassen als hier, waere
# die Zuordnung reines Raten (->get(), ->name()) - dann nur melden, wenn er sich in allen geaendert hat.
VIELE = 6


def signaturen(php, wt, cache):
    """Signaturen einer webtrees-Fassung, im Cache nach Ordner und Aenderungszeit von app/Webtrees.php."""
    stand = str(os.path.getmtime(os.path.join(wt, "app", "Webtrees.php")))
    datei = os.path.join(cache, "sig-" + hashlib.sha256((os.path.realpath(wt) + stand).encode()).hexdigest()[:16] + ".json")
    if not os.path.isfile(datei):
        r = subprocess.run([php, os.path.join(HIER, "signaturen.php"), wt], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("signaturen.php: " + (r.stderr or r.stdout).strip()[-600:])
        os.makedirs(cache, exist_ok=True)
        with open(datei, "w", encoding="utf-8") as f:
            f.write(r.stdout)
    with open(datei, encoding="utf-8") as f:
        return json.load(f)


def _kurz(klasse):
    return klasse.rsplit("\\", 1)[-1]


def _unterschiede(alt, neu, args, benannt):
    """Was sich an einer Signatur geaendert hat - nur soweit es einen Aufruf mit `args` Argumenten betrifft.

    Aendert sich ein Parameter, den das Modul nie uebergibt (er hat einen Vorgabewert), bricht nichts.
    """
    texte = []
    if alt["r"] != neu["r"]:
        texte.append(f"returns {neu['r']} (was {alt['r']})")
    for nr, (name, typ, _) in enumerate(neu["p"]):
        if nr >= len(alt["p"]):
            # Neuer Pflichtparameter, den das Modul nicht uebergibt
            if not neu["p"][nr][2] and nr >= args and name not in benannt:
                texte.append(f"new required parameter {nr + 1} ${name}: {typ}")
            continue
        uebergeben = nr < args or name in benannt or alt["p"][nr][0] in benannt
        if uebergeben and alt["p"][nr][1] != typ:
            texte.append(f"parameter {nr + 1} ${name}: {typ} (was {alt['p'][nr][1]})")
        if uebergeben and name in benannt and alt["p"][nr][0] != name:
            texte.append(f"parameter {nr + 1} is now called ${name} (was ${alt['p'][nr][0]})")
    if args > len(neu["p"]) and not (neu["p"] and neu["p"][-1][1].endswith("...")) and len(alt["p"]) > len(neu["p"]):
        texte.append(f"takes {len(neu['p'])} parameter(s) now (was {len(alt['p'])})")
    return texte


def aenderungen(alt, neu, kern):
    """Was sich fuer dieses Modul von `alt` nach `neu` geaendert hat. `kern`: Ergebnis des Kernabgleichs."""
    m_alt = {k.lower(): (k, v) for k, v in alt["methoden"].items()}
    m_neu = {k.lower(): (k, v) for k, v in neu["methoden"].items()}
    f_alt = {k.lower(): (k, v) for k, v in alt["funktionen"].items()}
    f_neu = {k.lower(): (k, v) for k, v in neu["funktionen"].items()}

    # Methodenname -> Klassen, die ihn in beiden Fassungen haben
    nach_name = {}
    for k in m_alt:
        if k in m_neu:
            nach_name.setdefault(k.rsplit("::", 1)[1], []).append(k)

    funde = []
    for schluessel, wo in sorted(kern.get("aufrufe", {}).items()):
        art, name = schluessel[0], schluessel[2:]
        basis = {"datei": wo["datei"], "zeile": wo["zeile"], "anzahl": wo["anzahl"], "weiche": wo["weiche"]}
        args, benannt = wo.get("args", 0), wo.get("benannt", [])
        if art == "M" and name in m_alt and name in m_neu:
            texte = _unterschiede(m_alt[name][1], m_neu[name][1], args, benannt)
            if texte:
                klasse, methode = m_neu[name][0].rsplit("::", 1)
                funde.append({**basis, "art": "method", "name": f"{_kurz(klasse)}::{methode}()", "was": texte})
        elif art == "F" and name in f_alt and name in f_neu:
            texte = _unterschiede(f_alt[name][1], f_neu[name][1], args, benannt)
            if texte:
                funde.append({**basis, "art": "function", "name": f"{f_neu[name][0]}()", "was": texte})
        elif art == "O" and name in nach_name:
            # Die Klasse ist unbekannt. Gleiche Aenderungen in mehreren Klassen (geerbt, Trait) zusammenfassen.
            gruppen = {}
            for k in nach_name[name]:
                texte = _unterschiede(m_alt[k][1], m_neu[k][1], args, benannt)
                if texte:
                    gruppen.setdefault(tuple(texte), []).append(_kurz(m_neu[k][0].rsplit("::", 1)[0]))
            betroffen = sum(len(v) for v in gruppen.values())
            if betroffen and (len(nach_name[name]) <= VIELE or betroffen == len(nach_name[name])):
                methode = m_neu[nach_name[name][0]][0].rsplit("::", 1)[1]
                for texte, klassen in sorted(gruppen.items()):
                    funde.append({**basis, "art": "object-method", "name": f"->{methode}()", "klassen": sorted(klassen),
                                  "was": list(texte)})

    # Bibliotheken, die webtrees nicht mehr mitliefert
    weg = {paket: raeume for paket, raeume in alt["pakete"].items() if paket not in neu["pakete"]}
    for klasse, wo in sorted(kern.get("fremd", {}).items()):
        # Mehrere Pakete teilen sich einen Namensraum (Illuminate\Support\...): das mit dem laengsten passenden nehmen,
        # damit jede Klasse nur einmal erscheint.
        treffer = [(len(r), paket) for paket, raeume in weg.items() for r in raeume
                   if r and klasse.lower().startswith(r.lower())]
        if treffer:
            funde.append({"datei": wo["datei"], "zeile": wo["zeile"], "anzahl": wo["anzahl"], "weiche": wo["weiche"],
                          "art": "library", "name": klasse,
                          # Gleich lange Namensraeume: alle nennen statt eines zu raten
                          "paket": ", ".join(sorted(p for n, p in treffer if n == max(treffer)[0]))})
    return funde
