"""Tri des adresses e-mail selon la décision n° 4 du PRD.

Pour un entrepreneur individuel, une adresse chez un fournisseur grand public est
personnelle, sauf si elle est générique (contact@, info@…) ou au nom de l'enseigne.
"""

from __future__ import annotations

from devanture.sourcing.dedoublonnage import normaliser

FOURNISSEURS_GRAND_PUBLIC = {
    "gmail.com",
    "googlemail.com",
    "hotmail.com",
    "hotmail.fr",
    "outlook.com",
    "outlook.fr",
    "live.com",
    "live.fr",
    "msn.com",
    "yahoo.com",
    "yahoo.fr",
    "icloud.com",
    "me.com",
    "orange.fr",
    "wanadoo.fr",
    "free.fr",
    "sfr.fr",
    "neuf.fr",
    "bbox.fr",
    "laposte.net",
    "aol.com",
    "aol.fr",
    "gmx.fr",
    "gmx.com",
    "numericable.fr",
    "club-internet.fr",
    "aliceadsl.fr",
    "cegetel.net",
    "noos.fr",
    "voila.fr",
    "protonmail.com",
    "proton.me",
}

DEBUTS_GENERIQUES = (
    "contact",
    "info",
    "accueil",
    "bonjour",
    "hello",
    "rdv",
    "rendezvous",
    "devis",
    "salon",
    "boutique",
    "atelier",
    "secretariat",
    "commercial",
    "direction",
)

# Mots trop courants pour prouver qu'une adresse porte le nom de l'enseigne.
_MOTS_FAIBLES = {"salon", "coiffure", "coiffeur", "plomberie", "chauffage", "sarl", "les"}


def domaine(email: str) -> str:
    return email.rpartition("@")[2].lower()


def est_grand_public(email: str) -> bool:
    return domaine(email) in FOURNISSEURS_GRAND_PUBLIC


def _local(email: str) -> str:
    return "".join(c for c in normaliser(email.partition("@")[0]) if c.isalnum())


def est_generique(email: str) -> bool:
    return _local(email).startswith(DEBUTS_GENERIQUES)


def porte_le_nom_de_l_enseigne(email: str, enseigne: str, dirigeants: tuple[str, ...]) -> bool:
    """Vrai si la partie avant @ contient un mot distinctif de l'enseigne, qui n'est pas
    le nom ou le prénom d'un dirigeant (« coiffure-jean » chez Jean Dupont ne compte pas)."""
    local = _local(email)
    noms_personnes = {m for d in dirigeants for m in normaliser(d).split()}
    mots = {
        m
        for m in normaliser(enseigne).split()
        if len(m) >= 4 and m not in _MOTS_FAIBLES and m not in noms_personnes
    }
    return any(m in local for m in mots)


def adresses_utilisables(
    emails: list[str], enseigne: str, entrepreneur_individuel: bool, dirigeants: tuple[str, ...]
) -> list[str]:
    """Les adresses qu'on a le droit d'utiliser, dans l'ordre de préférence :
    génériques d'abord, comme le recommande le PRD (section 10)."""
    gardees = [
        e
        for e in emails
        if not entrepreneur_individuel
        or not est_grand_public(e)
        or est_generique(e)
        or porte_le_nom_de_l_enseigne(e, enseigne, dirigeants)
    ]
    return sorted(gardees, key=lambda e: not est_generique(e))
