"""Construction de la fiche d'une entreprise.

La fiche a deux parties :
- `faits` : copiés en Python depuis la base, avec leur source. L'IA n'y touche pas, ce
  qui rend toute invention impossible dans cette partie (règle 6).
- `editorial` : choisi par Claude Code (famille de mise en page, couleurs, titres). Ces
  textes ne doivent contenir aucun fait ; `controles.py` le vérifie.
Tout ce qu'on ne sait pas est listé dans `a_completer` et s'affichera « à compléter ».
"""

from __future__ import annotations

import json
from pathlib import Path

from devanture.modeles import Fait

# Faits affichables sur une maquette, dans l'ordre. L'e-mail sert au message, pas au site.
# Latitude et longitude ne sont pas écrites sur la page : elles placent la carte.
CHAMPS_AFFICHABLES = (
    "nom",
    "adresse",
    "code_postal",
    "ville",
    "telephone",
    "horaires",
    "latitude",
    "longitude",
)
# Sections qu'une maquette aura toujours, mais qu'aucune source ouverte ne renseigne.
SECTIONS_SANS_SOURCE = ("services", "tarifs", "photos", "presentation")


def faits_affichables(faits: list[Fait]) -> dict[str, dict[str, str]]:
    """Premier fait connu pour chaque champ affichable, avec sa source."""
    resultat: dict[str, dict[str, str]] = {}
    for f in faits:
        if f.champ in CHAMPS_AFFICHABLES and f.champ not in resultat and f.valeur.strip():
            resultat[f.champ] = {
                "valeur": f.valeur,
                "source": f.source,
                "url_source": f.url_source,
            }
    return resultat


def construire(entreprise_id: int, metier: str, faits: list[Fait]) -> dict:
    """Partie factuelle de la fiche, sans IA."""
    connus = faits_affichables(faits)
    manquants = [c for c in CHAMPS_AFFICHABLES if c not in connus]
    return {
        "entreprise_id": entreprise_id,
        "metier": metier,
        "faits": connus,
        "a_completer": manquants + list(SECTIONS_SANS_SOURCE),
    }


def chemin_fiche(dossiers: Path, entreprise_id: int) -> Path:
    return dossiers / str(entreprise_id) / "fiche.json"


def ecrire(fiche: dict, dossiers: Path) -> Path:
    chemin = chemin_fiche(dossiers, fiche["entreprise_id"])
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(fiche, ensure_ascii=False, indent=2), encoding="utf-8")
    return chemin
