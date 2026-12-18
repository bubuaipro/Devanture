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
    familles: tuple[str, ...]
    chemin_base: Path
    chemin_dossiers: Path
    chemin_site: Path
    chemin_polices: Path
    chemin_photos: Path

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
        familles=tuple(brut["maquettes"]["familles"]),
        chemin_base=Path(brut["chemins"]["base"]),
        chemin_dossiers=Path(brut["chemins"]["dossiers"]),
        chemin_site=Path(brut["chemins"]["site"]),
        chemin_polices=Path(brut["chemins"]["polices"]),
        chemin_photos=Path(brut["chemins"]["photos"]),
    )
