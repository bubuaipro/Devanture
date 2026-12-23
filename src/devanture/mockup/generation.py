"""Génération de la maquette HTML/CSS statique à partir d'une fiche.

Règle 8 : bandeau « Proposition non officielle », `noindex`, adresse aléatoire,
suppression après 30 jours. Les données d'OpenStreetMap sont échappées par Jinja2
(`autoescape`) : un nom contenant du HTML ne peut rien injecter dans la page.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from devanture.mockup import formats
from devanture.mockup.identite import Identite

GABARITS = Path(__file__).resolve().parents[3] / "templates"
DUREE_DE_VIE = timedelta(days=30)
_MOIS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


@dataclass(frozen=True)
class Expediteur:
    nom: str
    email: str


def date_fr(d: date) -> str:
    return f"{d.day} {_MOIS[d.month - 1]} {d.year}"


def nouveau_jeton() -> str:
    """Adresse impossible à deviner : 16 caractères aléatoires (96 bits)."""
    return secrets.token_urlsafe(12)


def enseigne(nom: str) -> str:
    """Le tiret entre deux mots reste collé au premier : jamais en début de ligne."""
    return re.sub(r"\s+([-–—])\s+", "\u00a0\\1 ", nom)


def carte(latitude: str, longitude: str) -> dict | None:
    """Carte OpenStreetMap intégrée (iframe), centrée sur l'entreprise, avec un marqueur.

    L'iframe charge la carte depuis openstreetmap.org : la maquette elle-même reste sans
    JavaScript, et la carte n'est chargée que si l'on descend jusqu'à elle.
    """
    try:
        lat, lon = float(latitude), float(longitude)
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    d_lat, d_lon = 0.0025, 0.004  # environ 550 m de large : la rue et ses voisines
    bbox = f"{lon - d_lon:.5f},{lat - d_lat:.5f},{lon + d_lon:.5f},{lat + d_lat:.5f}"
    return {
        "src": "https://www.openstreetmap.org/export/embed.html"
        f"?bbox={bbox}&layer=mapnik&marker={lat:.6f},{lon:.6f}",
        "lien": f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=18/{lat:.6f}/{lon:.6f}",
    }


def contexte(
    fiche: dict,
    metier: str,
    identite: Identite,
    expediteur: Expediteur,
    aujourd_hui: date,
    photo: dict | None = None,
    lieu: str = "",
) -> dict:
    faits = fiche["faits"]

    def valeur(champ: str) -> str:
        return faits.get(champ, {}).get("valeur", "")

    nom = valeur("nom")
    tel = formats.telephone(valeur("telephone"))
    sujet = quote(f"Suppression de la maquette {nom}")
    return {
        "nom": nom,
        "nom_enseigne": enseigne(nom),
        "lieu": lieu or "à la boutique",
        "carte": carte(valeur("latitude"), valeur("longitude")),
        "metier": metier,
        "adresse": valeur("adresse"),
        "code_postal": valeur("code_postal"),
        "ville": valeur("ville"),
        "telephone": {"affichage": tel[0], "lien": tel[1]} if tel else None,
        "horaires": formats.horaires(valeur("horaires")) if valeur("horaires") else None,
        "lien_carte": faits.get("adresse", faits.get("nom", {})).get("url_source", ""),
        "sources_texte": " et ".join(
            formats.de(s) for s in sorted({f["source"] for f in faits.values()})
        ),
        "editorial": fiche["editorial"],
        "palette": identite.palette,
        "typo": {"titre": identite.police_titre[0], "texte": identite.police_texte[0]},
        "expediteur": expediteur,
        "lien_suppression": f"mailto:{expediteur.email}?subject={sujet}",
        "cree_le": date_fr(aujourd_hui),
        "expire_le": date_fr(aujourd_hui + DUREE_DE_VIE),
        "photo": photo,
    }


def rendre(
    fiche: dict,
    metier: str,
    identite: Identite,
    expediteur: Expediteur,
    polices_css: str,
    aujourd_hui: date,
    photo: dict | None = None,
    lieu: str = "",
) -> str:
    env = Environment(
        loader=FileSystemLoader(GABARITS),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    gabarit = env.get_template(f"{identite.famille}/index.html.j2")
    return gabarit.render(
        polices_css=polices_css,
        **contexte(fiche, metier, identite, expediteur, aujourd_hui, photo, lieu),
    )


def preparer_site(racine: Path) -> None:
    """Fichiers communs du projet Cloudflare Pages : rien d'indexable, nulle part."""
    racine.mkdir(parents=True, exist_ok=True)
    (racine / "_headers").write_text(
        "/*\n  X-Robots-Tag: noindex, nofollow, noarchive\n  Referrer-Policy: no-referrer\n",
        encoding="utf-8",
    )
    (racine / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (racine / "index.html").write_text(
        '<!DOCTYPE html><html lang="fr"><meta charset="utf-8">'
        '<meta name="robots" content="noindex"><title>Devanture</title>'
        "<p>Rien à voir ici.</p></html>\n",
        encoding="utf-8",
    )
