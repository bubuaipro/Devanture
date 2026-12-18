"""Mise en forme française des faits bruts d'OpenStreetMap."""

from __future__ import annotations

import re

_JOURS = {
    "Mo": "lundi",
    "Tu": "mardi",
    "We": "mercredi",
    "Th": "jeudi",
    "Fr": "vendredi",
    "Sa": "samedi",
    "Su": "dimanche",
}
_REGLE = re.compile(
    r"^(?P<jours>(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:[-,](?:Mo|Tu|We|Th|Fr|Sa|Su))*)\s+"
    r"(?P<heures>off|closed|\d{2}:\d{2}-\d{2}:\d{2}(?:,\d{2}:\d{2}-\d{2}:\d{2})*)$"
)


def _heure(h: str) -> str:
    heures, minutes = h.split(":")
    return f"{int(heures)} h" + ("" if minutes == "00" else f" {minutes}")


def _jours(texte: str) -> str:
    morceaux = []
    for partie in texte.split(","):
        if "-" in partie:
            debut, fin = partie.split("-")
            morceaux.append(f"du {_JOURS[debut]} au {_JOURS[fin]}")
        else:
            morceaux.append(_JOURS[partie])
    texte_fr = ", ".join(morceaux)
    return texte_fr[0].upper() + texte_fr[1:]


def horaires(brut: str) -> list[tuple[str, str]] | None:
    """« Tu-Sa 09:00-19:00; Mo off » -> [("Du mardi au samedi", "9 h – 19 h"), ("Lundi",
    "fermé")]. Renvoie None si le format n'est pas reconnu : mieux vaut « à compléter »
    qu'un horaire mal traduit."""
    lignes = []
    regles = []
    for regle in (r.strip() for r in brut.split(";") if r.strip()):
        m = _REGLE.match(regle)
        if not m:
            return None
        regles.append(m)
    # Dans l'ordre de la semaine, quel que soit l'ordre d'OpenStreetMap.
    ordre = list(_JOURS)
    for m in sorted(regles, key=lambda m: ordre.index(m["jours"][:2])):
        if m["heures"] in ("off", "closed"):
            heures = "fermé"
        else:
            plages = [p.split("-") for p in m["heures"].split(",")]
            heures = " et ".join(f"{_heure(a)} – {_heure(b)}" for a, b in plages)
        lignes.append((_jours(m["jours"]), heures))
    return lignes or None


def telephone(brut: str) -> tuple[str, str] | None:
    """(affichage, lien tel:) pour un numéro français, ou None s'il est inexploitable.

    « +33 1 23 45 67 89 », « 0123456789 » -> (« 01 23 45 67 89 », « tel:+33123456789 »).
    """
    chiffres = re.sub(r"[^\d+]", "", brut.split(";")[0])
    if chiffres.startswith("+33"):
        national = "0" + chiffres[3:]
    elif chiffres.startswith("0033"):
        national = "0" + chiffres[4:]
    else:
        national = chiffres
    if not re.fullmatch(r"0\d{9}", national):
        return None
    affichage = " ".join(national[i : i + 2] for i in range(0, 10, 2))
    return affichage, "tel:+33" + national[1:]


def de(nom: str) -> str:
    """« de » avec élision : « d'OpenStreetMap », « de l'API… »."""
    return f"d'{nom}" if nom[:1].lower() in "aeiouyhéèêàâîôû" else f"de {nom}"
