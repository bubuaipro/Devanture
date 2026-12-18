"""Source OpenStreetMap, via l'API Overpass.

Cherche, dans la zone de config.toml, les commerces d'un métier qui publient une adresse
e-mail dans OpenStreetMap et n'y déclarent aucun site. Les chaînes (tag `brand`) sont
exclues dès la requête.

Logique de réessai et analyse de la réponse reprises d'Alizée Prospection (`osm.py`).
"""

from __future__ import annotations

import time
from collections.abc import Callable

import requests

from devanture.config import Config, Metier
from devanture.modeles import Candidat, Fait
from devanture.outreach.emails import est_utilisable

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Miroir de repli : l'instance principale renvoie souvent des erreurs 504.
OVERPASS_MIROIR = "https://overpass.kumi.systems/api/interpreter"
USER_AGENT = "devanture/0.1 (+https://github.com/bubuaipro/Devanture)"
SOURCE = "OpenStreetMap"

_CLES_EMAIL = ("email", "contact:email")
_CLES_SITE = ("website", "contact:website", "url")
_CLES_TELEPHONE = ("phone", "contact:phone")


def construire_requete(metier: Metier, zone_iso: str) -> str:
    """Requête Overpass : le métier, avec e-mail, sans site ni marque, dans la zone.

    `[!"cle"]` signifie « sans ce tag ». Une ligne par couple (tag du métier, clé d'e-mail),
    car Overpass ne sait pas écrire « email OU contact:email » dans un seul filtre.
    """
    sans = "".join(f'[!"{cle}"]' for cle in (*_CLES_SITE, "brand", "brand:wikidata"))
    lignes = [
        f'  nwr["{k}"="{v}"]["{cle_email}"]{sans}(area.zone);'
        for k, v in metier.osm_tags
        for cle_email in _CLES_EMAIL
    ]
    return (
        "[out:json][timeout:180];\n"
        f'area["ISO3166-2"="{zone_iso}"]["admin_level"="4"]->.zone;\n'
        "(\n" + "\n".join(lignes) + "\n);\n"
        "out center tags;"
    )


def _url_objet(element: dict) -> str:
    return f"https://www.openstreetmap.org/{element.get('type')}/{element.get('id')}"


def _premiere(tags: dict, cles: tuple[str, ...]) -> str:
    return next((tags[c].strip() for c in cles if tags.get(c, "").strip()), "")


def _emails(tags: dict) -> list[str]:
    """Toutes les adresses utilisables. OSM sépare plusieurs valeurs par « ; »."""
    vus: list[str] = []
    for cle in _CLES_EMAIL:
        for brut in tags.get(cle, "").split(";"):
            email = brut.strip().lower()
            if email and est_utilisable(email) and email not in vus:
                vus.append(email)
    return vus


def analyser_reponse(brut: dict, metier: Metier) -> list[Candidat]:
    """Transforme la réponse Overpass en candidats. Ignore les objets sans nom ou sans
    e-mail utilisable, et ceux qui déclarent un site (filet de sécurité)."""
    candidats: list[Candidat] = []
    for element in brut.get("elements", []):
        tags = element.get("tags", {})
        nom = tags.get("name", "").strip()
        emails = _emails(tags)
        if not nom or not emails or _premiere(tags, _CLES_SITE):
            continue

        url = _url_objet(element)

        def fait(champ: str, valeur: str, url: str = url) -> Fait:
            return Fait(champ=champ, valeur=valeur, source=SOURCE, url_source=url)

        faits = [fait("nom", nom), *(fait("email", e) for e in emails)]
        rue = " ".join(x for x in (tags.get("addr:housenumber"), tags.get("addr:street")) if x)
        for champ, valeur in (
            ("adresse", rue),
            ("code_postal", tags.get("addr:postcode", "")),
            ("ville", tags.get("addr:city", "")),
            ("telephone", _premiere(tags, _CLES_TELEPHONE)),
            ("horaires", tags.get("opening_hours", "")),
            ("latitude", str(element.get("lat") or element.get("center", {}).get("lat", ""))),
            ("longitude", str(element.get("lon") or element.get("center", {}).get("lon", ""))),
        ):
            if valeur.strip():
                faits.append(fait(champ, valeur.strip()))

        candidats.append(
            Candidat(
                cle=f"osm:{element.get('type')}/{element.get('id')}",
                nom=nom,
                metier=metier.cle,
                faits=faits,
            )
        )
    return candidats


Poster = Callable[[str, str], dict]


def _poster(url: str, requete: str) -> dict:
    reponse = requests.post(
        url, data={"data": requete}, headers={"User-Agent": USER_AGENT}, timeout=200
    )
    reponse.raise_for_status()
    return reponse.json()


def interroger(
    requete: str,
    urls: tuple[str, ...] = (OVERPASS_URL, OVERPASS_MIROIR),
    poster: Poster | None = None,
    attendre: Callable[[float], None] | None = None,
    essais: int = 3,
) -> dict:
    """Envoie la requête avec réessais, puis bascule sur le miroir.

    `poster` et `attendre` sont injectables pour que les tests ne touchent pas le réseau.
    """
    poster = poster or _poster
    attendre = attendre or time.sleep
    derniere: Exception | None = None
    for url in urls:
        for i in range(essais):
            try:
                return poster(url, requete)
            except Exception as exc:  # 504 ou délai dépassé : souvent passager
                derniere = exc
                attendre(min(5 * (i + 1), 20))
    raise RuntimeError(f"Overpass injoignable après {essais} essais par serveur") from derniere


def sourcer(config: Config, cle_metier: str, poster: Poster | None = None) -> list[Candidat]:
    """Candidats OpenStreetMap pour un métier de la config."""
    metier = config.metier(cle_metier)
    brut = interroger(construire_requete(metier, config.zone_iso), poster=poster)
    return analyser_reponse(brut, metier)
