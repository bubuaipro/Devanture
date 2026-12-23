"""Deuxième recherche « sans site » (décision n° 2 du PRD) : un domaine au nom de
l'entreprise existe-t-il ? On ne visite aucun site, on interroge seulement le DNS."""

from __future__ import annotations

import socket
from collections.abc import Callable

from devanture.sourcing.dedoublonnage import normaliser

EXTENSIONS = (".fr", ".com")

Resoudre = Callable[[str], bool]


def _resout(nom_domaine: str) -> bool:
    try:
        socket.getaddrinfo(nom_domaine, 443)
    except (socket.gaierror, UnicodeError):
        return False
    return True


def dns_disponible(resoudre: Resoudre | None = None) -> bool:
    """Le DNS répond-il ? Sans lui, aucun domaine ne « existerait » et des entreprises qui
    ont un site seraient marquées « vérifiées » à tort."""
    return (resoudre or _resout)("data.gouv.fr")


def domaines_possibles(nom: str, ville: str = "") -> list[str]:
    """« Salon Fictif », Paris -> salonfictif.fr, salon-fictif.fr, salonfictif-paris.fr…"""
    mots = normaliser(nom).split()
    if not mots:
        return []
    bases = ["".join(mots), "-".join(mots)]
    v = "".join(normaliser(ville).split())
    if v:
        bases += ["".join(mots) + "-" + v, "-".join(mots) + "-" + v]
    vus: list[str] = []
    for base in bases:
        for ext in EXTENSIONS:
            if base + ext not in vus:
                vus.append(base + ext)
    return vus


def domaine_existant(nom: str, ville: str = "", resoudre: Resoudre | None = None) -> str:
    """Le premier domaine au nom de l'entreprise qui existe, ou ""."""
    resoudre = resoudre or _resout
    return next((d for d in domaines_possibles(nom, ville) if resoudre(d)), "")
