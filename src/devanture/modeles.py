"""Données échangées entre les étapes du pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Fait:
    """Une information sur une entreprise, toujours accompagnée de sa source (règle 6)."""

    champ: str
    valeur: str
    source: str  # ex. "OpenStreetMap"
    url_source: str  # page ou objet où l'information a été lue


@dataclass
class Candidat:
    """Entreprise trouvée par une source, avant vérification."""

    cle: str  # identifiant stable dans la source, ex. "osm:node/123"
    nom: str
    metier: str
    faits: list[Fait] = field(default_factory=list)

    def valeur(self, champ: str) -> str:
        """Première valeur connue pour ce champ, ou "" si absente."""
        return next((f.valeur for f in self.faits if f.champ == champ), "")
