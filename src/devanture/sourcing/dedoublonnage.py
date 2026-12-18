"""Dédoublonnage des candidats, inspiré d'Alizée Prospection (`dedupe.py`).

OpenStreetMap peut décrire un même commerce deux fois (un point et un bâtiment). On
garde le premier candidat pour une même clé, ou pour un même nom au même code postal.
"""

from __future__ import annotations

import unicodedata

from devanture.modeles import Candidat


def normaliser(texte: str) -> str:
    """Minuscules, sans accents ni ponctuation : « L'Atelier Coiff' » -> « latelier coiff »."""
    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    garde = "".join(c for c in sans_accents.lower() if c.isalnum() or c.isspace())
    return " ".join(garde.split())


def dedoublonner(candidats: list[Candidat]) -> list[Candidat]:
    cles_vues: set[str] = set()
    noms_vus: set[tuple[str, str]] = set()
    resultat: list[Candidat] = []
    for c in candidats:
        nom_lieu = (normaliser(c.nom), c.valeur("code_postal"))
        if c.cle in cles_vues or (nom_lieu[1] and nom_lieu in noms_vus):
            continue
        cles_vues.add(c.cle)
        if nom_lieu[1]:
            noms_vus.add(nom_lieu)
        resultat.append(c)
    return resultat
