"""Contrôles automatiques d'une maquette générée (règles 6 et 8, qualité)."""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path

POIDS_MAX = 1_000_000  # octets : page, CSS et polices compris
_BALISES = re.compile(r"<(script|style)\b.*?</\1>|<[^>]+>", re.S | re.I)


def texte_visible(html: str) -> str:
    return unescape(_BALISES.sub(" ", html))


def poids(dossier: Path) -> int:
    return sum(f.stat().st_size for f in dossier.rglob("*") if f.is_file())


def erreurs_maquette(html: str, dossier: Path, chiffres_autorises: list[str]) -> list[str]:
    """`chiffres_autorises` : textes sourcés ou calculés qui peuvent contenir des chiffres
    (téléphone, adresse, horaires, dates). Tout autre chiffre visible serait inventé."""
    erreurs = []
    if "Proposition non officielle" not in html:
        erreurs.append("bandeau « Proposition non officielle » absent")
    if not re.search(r'<meta name="robots" content="noindex', html):
        erreurs.append("balise noindex absente")
    if re.search(r"<script\b", html, re.I):
        erreurs.append("JavaScript présent")
    if re.search(r"https?://fonts\.(googleapis|gstatic)\.com", html):
        erreurs.append("polices chargées depuis Google")
    if re.search(r"<img\b", html, re.I) and "Photo d&#39;illustration" not in html:
        erreurs.append("légende de la photo absente")
    if poids(dossier) > POIDS_MAX:
        erreurs.append(f"maquette trop lourde ({poids(dossier)} octets)")

    reste = texte_visible(html)
    for autorise in sorted(chiffres_autorises, key=len, reverse=True):
        if autorise:
            reste = reste.replace(autorise, " ")
    inventes = re.findall(r"\d+", reste)
    if inventes:
        erreurs.append(f"chiffres sans source : {', '.join(sorted(set(inventes)))}")
    return erreurs
