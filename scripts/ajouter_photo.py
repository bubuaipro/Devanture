"""Ajoute une photo d'illustration pour un métier (règle 7).

Usage :
    python scripts/ajouter_photo.py coiffeur photo.jpg --auteur "Nom" \
        --source Unsplash --url https://unsplash.com/photos/... --alt "Description"

Crée assets/photos/<métier>/ avec deux WebP (800 et 1600 px de large) recadrés en 16:9,
compressés pour tenir à deux sous 250 Ko, et le fichier photo.toml avec la licence.
Nécessite Pillow : pip install -e ".[outils]".
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path

from PIL import Image

POIDS_MAX = 250_000
LICENCES = {"Unsplash": "Licence Unsplash", "Pexels": "Licence Pexels"}


def recadrer_16_9(image: Image.Image) -> Image.Image:
    largeur, hauteur = image.size
    cible = largeur * 9 // 16
    if cible <= hauteur:
        haut = (hauteur - cible) // 2
        return image.crop((0, haut, largeur, haut + cible))
    nouvelle_largeur = hauteur * 16 // 9
    gauche = (largeur - nouvelle_largeur) // 2
    return image.crop((gauche, 0, gauche + nouvelle_largeur, hauteur))


def encoder(image: Image.Image, largeur: int, qualite: int) -> bytes:
    taille = (largeur, largeur * 9 // 16)
    tampon = io.BytesIO()
    image.resize(taille, Image.LANCZOS).save(tampon, "WEBP", quality=qualite, method=6)
    return tampon.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("metier")
    parser.add_argument("image", type=Path)
    parser.add_argument("--auteur", required=True)
    parser.add_argument("--source", required=True, choices=sorted(LICENCES))
    parser.add_argument("--url", required=True)
    parser.add_argument("--alt", required=True)
    args = parser.parse_args()

    image = recadrer_16_9(Image.open(args.image).convert("RGB"))
    for qualite in range(80, 30, -5):
        fichiers = {lg: encoder(image, lg, qualite) for lg in (800, 1600)}
        if sum(len(f) for f in fichiers.values()) <= POIDS_MAX:
            break
    else:
        raise SystemExit("Impossible de descendre sous 250 Ko : choisis une image plus simple.")

    dossier = Path("assets/photos") / args.metier
    dossier.mkdir(parents=True, exist_ok=True)
    noms = {}
    for largeur, contenu in fichiers.items():
        noms[largeur] = f"{args.metier}-{largeur}.webp"
        (dossier / noms[largeur]).write_bytes(contenu)
    toml = (
        f'auteur = "{args.auteur}"\nsource = "{args.source}"\nurl_source = "{args.url}"\n'
        f'licence = "{LICENCES[args.source]}"\nalt = "{args.alt}"\nratio = [16, 9]\n\n'
        f'[fichiers]\n800 = "{noms[800]}"\n1600 = "{noms[1600]}"\n'
    )
    (dossier / "photo.toml").write_text(toml, encoding="utf-8")
    total = sum(len(f) for f in fichiers.values()) // 1024
    print(f"Photo ajoutée dans {dossier} ({total} Ko, qualité {qualite}).")


if __name__ == "__main__":
    main()
