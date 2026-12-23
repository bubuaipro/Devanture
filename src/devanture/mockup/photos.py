"""Photos d'illustration par métier (règle 7 : libres de droits, licence notée).

Chaque métier peut avoir un dossier `assets/photos/<métier>/` avec un `photo.toml` :
auteur, source, URL de la page source, licence, texte alternatif, ratio, et les
fichiers WebP par largeur. Une photo incomplète ou trop lourde est ignorée : la
maquette garde alors son cadre « À compléter ».
"""

from __future__ import annotations

import shutil
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

POIDS_MAX_PHOTOS = 250_000  # octets, toutes tailles confondues
_CHAMPS_OBLIGATOIRES = ("auteur", "source", "url_source", "licence", "alt")


@dataclass(frozen=True)
class Photo:
    fichiers: dict[int, Path]  # largeur en pixels -> fichier
    auteur: str
    source: str
    url_source: str
    licence: str
    alt: str
    ratio: tuple[int, int]


def charger(dossier: Path, metier: str) -> Photo | None:
    chemin = dossier / metier / "photo.toml"
    if not chemin.exists():
        return None
    with open(chemin, "rb") as f:
        brut = tomllib.load(f)
    if any(not str(brut.get(c, "")).strip() for c in _CHAMPS_OBLIGATOIRES):
        print(f"[photos] {chemin} incomplet : photo ignorée.", file=sys.stderr)
        return None
    fichiers = {
        int(largeur): chemin.parent / nom for largeur, nom in brut.get("fichiers", {}).items()
    }
    if not fichiers or not all(f.exists() for f in fichiers.values()):
        print(f"[photos] fichier manquant pour {metier} : photo ignorée.", file=sys.stderr)
        return None
    if sum(f.stat().st_size for f in fichiers.values()) > POIDS_MAX_PHOTOS:
        print(f"[photos] photos de {metier} trop lourdes : photo ignorée.", file=sys.stderr)
        return None
    largeur, hauteur = brut.get("ratio", [16, 9])
    return Photo(
        fichiers=fichiers,
        auteur=brut["auteur"],
        source=brut["source"],
        url_source=brut["url_source"],
        licence=brut["licence"],
        alt=brut["alt"],
        ratio=(largeur, hauteur),
    )


def copier(photo: Photo, destination: Path) -> dict:
    """Copie les fichiers dans `destination/photos/` et renvoie le contexte du gabarit."""
    (destination / "photos").mkdir(parents=True, exist_ok=True)
    for fichier in photo.fichiers.values():
        shutil.copyfile(fichier, destination / "photos" / fichier.name)
    largeurs = sorted(photo.fichiers)
    plus_grande = largeurs[-1]
    return {
        "src": f"photos/{photo.fichiers[plus_grande].name}",
        "srcset": ", ".join(f"photos/{photo.fichiers[lg].name} {lg}w" for lg in largeurs),
        "alt": photo.alt,
        "credit": f"Photo d'illustration · {photo.auteur} / {photo.source}",
        "url_source": photo.url_source,
        "largeur": plus_grande,
        "hauteur": plus_grande * photo.ratio[1] // photo.ratio[0],
    }
