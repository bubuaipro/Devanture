"""Polices Google Fonts copiées à côté de la maquette.

On ne charge pas les polices depuis les serveurs de Google au moment de l'affichage :
cela transmettrait l'adresse IP des visiteurs à Google, ce que la CNIL et la justice
européenne jugent contraire au RGPD sans consentement. On les télécharge une fois, puis
on les sert avec la page.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote_plus

import requests

CSS_URL = "https://fonts.googleapis.com/css2"
# Sans navigateur moderne déclaré, Google renvoie des formats anciens au lieu de woff2.
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
_BLOC = re.compile(r"/\* (?P<sous_ensemble>[\w-]+) \*/\s*(?P<regle>@font-face \{.*?\})", re.S)
_URL = re.compile(r"url\((https://fonts\.gstatic\.com/[^)]+\.woff2)\)")

Telecharger = Callable[[str], bytes]


def _telecharger(url: str) -> bytes:
    reponse = requests.get(url, headers={"User-Agent": _UA}, timeout=30)
    reponse.raise_for_status()
    return reponse.content


def url_css(familles: list[tuple[str, str]]) -> str:
    """`familles` : (nom Google Fonts, graisses), ex. ("Atkinson Hyperlegible", "400;700")."""
    morceaux = "&".join(f"family={quote_plus(f)}:wght@{poids}" for f, poids in familles)
    return f"{CSS_URL}?{morceaux}&display=swap"


def preparer(
    familles: list[tuple[str, str]],
    destination: Path,
    cache: Path,
    telecharger: Telecharger | None = None,
) -> str:
    """Copie les fichiers woff2 (jeu « latin » seulement) dans `destination` et renvoie
    les règles @font-face qui pointent vers eux, en chemins relatifs."""
    telecharger = telecharger or _telecharger
    css = telecharger(url_css(familles)).decode("utf-8")
    destination.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    regles = []
    for bloc in _BLOC.finditer(css):
        if bloc["sous_ensemble"] != "latin":
            continue
        regle = bloc["regle"]
        for url in _URL.findall(regle):
            nom = hashlib.sha1(url.encode()).hexdigest()[:12] + ".woff2"
            en_cache = cache / nom
            if not en_cache.exists():
                en_cache.write_bytes(telecharger(url))
            (destination / nom).write_bytes(en_cache.read_bytes())
            regle = regle.replace(url, f"polices/{nom}")
        regles.append(regle)
    return "\n".join(regles)
