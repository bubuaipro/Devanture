"""Filtrage des adresses e-mail parasites.

Repris d'Alizée Prospection (`sourcing/enrich.py`, `is_usable_email`).
"""

from __future__ import annotations

import re

# Adresses trouvées dans le code des sites (suivi d'erreurs, hébergeurs, gabarits) :
# jamais un vrai contact.
_DOMAINES_BLOQUES = (
    "sentry",
    "wixpress",
    "wix.com",
    "squarespace",
    "godaddy",
    "jimdo",
    "example.",
    "domain.com",
    "domaine.com",
    "email.com",
    "votre-site",
    "yoursite",
)
_DEBUTS_BLOQUES = ("noreply", "no-reply", "donotreply", "do-not-reply", "postmaster")
# « logo@2x.png » ressemble à une adresse : on écarte les noms de fichiers.
_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".js", ".css")
_FORME = re.compile(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}")


def est_utilisable(email: str) -> bool:
    """Faux pour une adresse mal formée, technique ou parasite."""
    email = email.strip().lower()
    if not _FORME.fullmatch(email) or email.endswith(_EXTENSIONS):
        return False
    local, _, domaine = email.rpartition("@")
    if any(morceau in domaine for morceau in _DOMAINES_BLOQUES):
        return False
    if local.startswith(_DEBUTS_BLOQUES):
        return False
    # Identifiants techniques longs en hexadécimal (ex. clés Sentry).
    if len(local) >= 20 and re.fullmatch(r"[0-9a-f]+", local):
        return False
    return True
