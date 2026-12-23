"""API Recherche d'entreprises (data.gouv.fr) : retrouver le SIREN d'un candidat.

Gratuite et sans clé. On cherche par nom et code postal, puis on ne garde un résultat
que s'il a un établissement au même code postal et un nom qui correspond. Sans code
postal, on cherche les entreprises du métier à moins de 100 m du point OpenStreetMap.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import requests

from devanture.sourcing.dedoublonnage import normaliser

API_URL = "https://recherche-entreprises.api.gouv.fr"
RAYON_KM = 0.1
SOURCE = "API Recherche d'entreprises"
USER_AGENT = "devanture/0.1 (+https://github.com/bubuaipro/Devanture)"

# Codes de nature juridique de l'entrepreneur individuel (INSEE).
NATURES_ENTREPRENEUR_INDIVIDUEL = {"1000"}


@dataclass(frozen=True)
class Entreprise:
    siren: str
    nom_officiel: str
    nature_juridique: str
    active: bool
    diffusion_partielle: bool
    opposition_commerciale: bool
    naf: str
    entrepreneur_individuel: bool
    dirigeants: tuple[str, ...]  # noms et prénoms, pour reconnaître une adresse perso

    @property
    def url(self) -> str:
        return f"https://annuaire-entreprises.data.gouv.fr/entreprise/{self.siren}"


# (chemin de l'API, paramètres) -> réponse JSON
Chercher = Callable[[str, dict], dict]


def _chercher(chemin: str, parametres: dict) -> dict:
    reponse = requests.get(
        f"{API_URL}/{chemin}", params=parametres, headers={"User-Agent": USER_AGENT}, timeout=30
    )
    reponse.raise_for_status()
    return reponse.json()


def _noms(resultat: dict) -> set[str]:
    """Tous les noms sous lesquels l'entreprise est connue, normalisés."""
    noms = {resultat.get("nom_complet") or "", resultat.get("nom_raison_sociale") or ""}
    for etab in [resultat.get("siege") or {}, *(resultat.get("matching_etablissements") or [])]:
        noms.add(etab.get("nom_commercial") or "")
        noms.update(etab.get("liste_enseignes") or [])
    return {normaliser(n) for n in noms if n}


def nom_correspond(nom_osm: str, noms_officiels: set[str]) -> bool:
    """Vrai si l'un des noms contient l'autre, après normalisation.

    Ex. « Salon Fictif » correspond à « SARL SALON FICTIF » ou à l'enseigne « SALON FICTIF ».
    """
    # Sans espaces, pour que « PDS Pro » corresponde à « PDS-PRO ».
    cible = normaliser(nom_osm).replace(" ", "")
    noms = {n.replace(" ", "") for n in noms_officiels}
    return bool(cible) and any(cible in n or (n and n in cible) for n in noms)


def _au_code_postal(resultat: dict, code_postal: str) -> bool:
    etabs = [resultat.get("siege") or {}, *(resultat.get("matching_etablissements") or [])]
    return any(e.get("code_postal") == code_postal for e in etabs)


def _vers_entreprise(r: dict) -> Entreprise:
    complements = r.get("complements") or {}
    nature = r.get("nature_juridique") or ""
    dirigeants = tuple(
        " ".join(x for x in (d.get("prenoms"), d.get("nom")) if x)
        for d in r.get("dirigeants") or []
        if d.get("type_dirigeant") == "personne physique"
    )
    return Entreprise(
        siren=r.get("siren", ""),
        nom_officiel=r.get("nom_complet") or "",
        nature_juridique=nature,
        active=r.get("etat_administratif") == "A",
        diffusion_partielle=r.get("statut_diffusion") != "O",
        opposition_commerciale=bool(r.get("opposition_diffusion_commerciale")),
        naf=r.get("activite_principale") or "",
        entrepreneur_individuel=nature in NATURES_ENTREPRENEUR_INDIVIDUEL
        or bool(complements.get("est_entrepreneur_individuel")),
        dirigeants=dirigeants,
    )


def trouver(nom: str, code_postal: str, chercher: Chercher | None = None) -> list[Entreprise]:
    """Entreprises qui correspondent au nom et au code postal (0, 1 ou plusieurs)."""
    chercher = chercher or _chercher
    brut = chercher("search", {"q": nom, "code_postal": code_postal, "per_page": 10})
    return [
        _vers_entreprise(r)
        for r in brut.get("results", [])
        if _au_code_postal(r, code_postal) and nom_correspond(nom, _noms(r))
    ]


def _a_l_adresse(resultat: dict, adresse: str) -> bool:
    """Vrai si un établissement est à cette adresse (« 3 Rue Jouet » ~ « 3 RUE JOUET 94700 … »)."""
    cible = normaliser(adresse)
    etabs = [resultat.get("siege") or {}, *(resultat.get("matching_etablissements") or [])]
    return bool(cible) and any(
        normaliser(e.get("adresse") or "").startswith(cible + " ") for e in etabs
    )


def trouver_par_adresse(
    adresse: str, code_postal: str, naf: tuple[str, ...], chercher: Chercher | None = None
) -> list[Entreprise]:
    """Entreprises du métier installées à cette adresse.

    Sert quand le nom d'OpenStreetMap diffère du répertoire : un entrepreneur individuel y
    est souvent enregistré à son propre nom (« Pascal Bruneau » pour « Ent. Bruneau P. »).
    Même adresse et même activité : c'est une preuve suffisante.
    """
    chercher = chercher or _chercher
    brut = chercher(
        "search",
        {
            "q": adresse,
            "code_postal": code_postal,
            "activite_principale": ",".join(naf),
            "per_page": 10,
        },
    )
    return [_vers_entreprise(r) for r in brut.get("results", []) if _a_l_adresse(r, adresse)]


def trouver_pres(
    nom: str, latitude: str, longitude: str, naf: tuple[str, ...], chercher: Chercher | None = None
) -> list[Entreprise]:
    """Entreprises du métier, à moins de 100 m du point, dont le nom correspond.

    Sert quand OpenStreetMap n'a pas de code postal. L'API géographique n'accepte pas
    de recherche par nom : on filtre le nom ici.
    """
    chercher = chercher or _chercher
    brut = chercher(
        "near_point",
        {
            "lat": latitude,
            "long": longitude,
            "radius": RAYON_KM,
            "activite_principale": ",".join(naf),
            "per_page": 25,
        },
    )
    return [_vers_entreprise(r) for r in brut.get("results", []) if nom_correspond(nom, _noms(r))]
