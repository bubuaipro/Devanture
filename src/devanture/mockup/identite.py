"""Identité visuelle d'une entreprise : palette et police tirées de son identifiant.

Le tirage est déterministe (empreinte SHA-256 de la clé) : une entreprise garde la
même identité à chaque génération, et deux voisines en reçoivent rarement la même.
Aucune IA ici : les combinaisons possibles sont choisies à la main dans config.toml,
ce qui garantit leur contraste et évite les palettes « par défaut ».
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from devanture.config import Identites


@dataclass(frozen=True)
class Identite:
    famille: str
    palette: dict[str, str]
    police_titre: tuple[str, str]
    police_texte: tuple[str, str]

    @property
    def polices(self) -> list[tuple[str, str]]:
        return [self.police_titre, self.police_texte]


def choisir(cle: str, famille: str, identites: Identites) -> Identite:
    empreinte = int.from_bytes(hashlib.sha256(cle.encode("utf-8")).digest()[:8], "big")
    palette = identites.palettes[empreinte % len(identites.palettes)]
    # Division avant le modulo : palette et police varient indépendamment.
    police = identites.polices_titre[
        (empreinte // len(identites.palettes)) % len(identites.polices_titre)
    ]
    return Identite(famille, dict(palette), police, identites.police_texte)
