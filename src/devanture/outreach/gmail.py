"""Dépôt d'un brouillon dans Gmail, par IMAP (règle 2 : jamais d'envoi).

IMAP ne sait pas envoyer : il ne peut que ranger un message dans un dossier. On le
range dans les Brouillons, Bastien le relit et clique lui-même sur « Envoyer ».
Connexion avec un mot de passe d'application Google, gardé dans `.env`.
"""

from __future__ import annotations

import imaplib
import re
import time
from collections.abc import Callable
from email.message import EmailMessage

HOTE = "imap.gmail.com"


class ErreurGmail(RuntimeError):
    pass


def dossier_brouillons(imap) -> str:
    """Nom du dossier Brouillons, quelle que soit la langue de Gmail (drapeau \\Drafts)."""
    statut, lignes = imap.list()
    if statut != "OK":
        raise ErreurGmail("liste des dossiers Gmail illisible")
    for brute in lignes:
        ligne = brute.decode("utf-8", "replace") if isinstance(brute, bytes) else str(brute)
        if "\\Drafts" in ligne:
            nom = re.search(r'"([^"]+)"\s*$', ligne) or re.search(r"(\S+)\s*$", ligne)
            if nom:
                return nom.group(1)
    raise ErreurGmail("dossier Brouillons introuvable dans Gmail")


class Brouillons:
    """Connexion IMAP ouverte le temps d'un lot : `with Brouillons(...) as b: b.deposer(m)`."""

    def __init__(
        self,
        utilisateur: str,
        mot_de_passe: str,
        ouvrir: Callable[[str], object] = imaplib.IMAP4_SSL,
    ):
        self._identifiants = (utilisateur, mot_de_passe)
        self._ouvrir = ouvrir
        self._imap = None
        self._dossier = ""

    def __enter__(self) -> Brouillons:
        try:
            self._imap = self._ouvrir(HOTE)
            self._imap.login(*self._identifiants)
        except (imaplib.IMAP4.error, OSError) as exc:
            raise ErreurGmail(f"connexion à Gmail refusée : {exc}") from exc
        self._dossier = dossier_brouillons(self._imap)
        return self

    def deposer(self, message: EmailMessage) -> None:
        statut, _ = self._imap.append(
            f'"{self._dossier}"',
            "(\\Draft)",
            imaplib.Time2Internaldate(time.time()),
            message.as_bytes(),
        )
        if statut != "OK":
            raise ErreurGmail("brouillon refusé par Gmail")

    def __exit__(self, *exc) -> None:
        try:
            self._imap.logout()
        except (imaplib.IMAP4.error, OSError, AttributeError):
            pass
