"""Lecture de config.toml. Le code ne contient aucun seuil, zone ou métier en dur."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_PAR_DEFAUT = Path("config.toml")


@dataclass(frozen=True)
class Metier:
    cle: str
    libelle: str
    osm_tags: tuple[tuple[str, str], ...]
    naf: tuple[str, ...]
    famille: str  # famille de mise en page de la maquette
    lieu: str = ""  # « au salon », « à l'institut »… pour le titre « Venir … »


@dataclass(frozen=True)
class Identites:
    """Palettes et polices d'une famille de mise en page."""

    palettes: tuple[dict[str, str], ...]
    polices_titre: tuple[tuple[str, str], ...]  # (famille Google Fonts, graisses)
    police_texte: tuple[str, str]


@dataclass(frozen=True)
class Config:
    zone_nom: str
    zone_iso: str
    departements: tuple[str, ...]
    metiers: dict[str, Metier]
    dossiers_par_semaine: int
    requetes_par_seconde: float
    pages_par_site: int
    seuil_audit: int
    identites: dict[str, Identites]
    chemin_base: Path
    chemin_dossiers: Path
    chemin_site: Path
    chemin_polices: Path
    chemin_photos: Path
    chemin_publication: Path
    projet_pages: str
    offre_prix: str
    offre_detail: str
    envois_par_jour: int
    relance_apres_jours: int
    pause_entre_envois: float

    def metier(self, cle: str) -> Metier:
        try:
            return self.metiers[cle]
        except KeyError:
            connus = ", ".join(sorted(self.metiers))
            raise ValueError(f"Métier inconnu : {cle!r}. Métiers connus : {connus}") from None


def charger_config(chemin: Path = CONFIG_PAR_DEFAUT) -> Config:
    with open(chemin, "rb") as f:
        brut = tomllib.load(f)

    metiers = {
        m["cle"]: Metier(
            cle=m["cle"],
            libelle=m["libelle"],
            osm_tags=tuple((k, v) for k, v in m["osm_tags"]),
            naf=tuple(m["naf"]),
            famille=m["famille"],
            lieu=m.get("lieu", ""),
        )
        for m in brut["metiers"]
    }
    return Config(
        zone_nom=brut["zone"]["nom"],
        zone_iso=brut["zone"]["iso"],
        departements=tuple(brut["zone"]["departements"]),
        metiers=metiers,
        dossiers_par_semaine=brut["plafonds"]["dossiers_par_semaine"],
        requetes_par_seconde=brut["plafonds"]["requetes_par_seconde"],
        pages_par_site=brut["plafonds"]["pages_par_site"],
        seuil_audit=brut["audit"]["seuil"],
        identites={
            famille: Identites(
                palettes=tuple(i["palettes"]),
                polices_titre=tuple((f, p) for f, p in i["polices_titre"]),
                police_texte=(i["police_texte"][0], i["police_texte"][1]),
            )
            for famille, i in brut["identites"].items()
        },
        chemin_base=Path(brut["chemins"]["base"]),
        chemin_dossiers=Path(brut["chemins"]["dossiers"]),
        chemin_site=Path(brut["chemins"]["site"]),
        chemin_polices=Path(brut["chemins"]["polices"]),
        chemin_photos=Path(brut["chemins"]["photos"]),
        chemin_publication=Path(brut["chemins"]["publication"]),
        projet_pages=brut["publication"]["projet"],
        offre_prix=brut["offre"]["prix"],
        offre_detail=brut["offre"].get("detail", ""),
        envois_par_jour=brut["envoi"]["par_jour"],
        relance_apres_jours=brut["envoi"]["relance_apres_jours"],
        pause_entre_envois=brut["envoi"]["pause_secondes"],
    )
