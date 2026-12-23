"""Envoi depuis le Gmail dédié à Devanture (règle 2, modifiée le 23 décembre 2026).

SMTP pour envoyer, IMAP pour voir qui a répondu : dès qu'une entreprise répond,
l'automate s'arrête pour elle et Bastien prend la main. Le même mot de passe
d'application sert aux deux.
"""

from __future__ import annotations

import imaplib
import smtplib
from collections.abc import Callable
from datetime import date
from email.message import EmailMessage

HOTE_SMTP = "smtp.gmail.com"
HOTE_IMAP = "imap.gmail.com"
_MOIS_IMAP = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class ErreurEnvoi(RuntimeError):
    pass


class Boite:
    """`with Boite(adresse, mot_de_passe) as b:` puis `b.envoyer(m)` et `b.a_repondu(...)`."""

    def __init__(
        self,
        adresse: str,
        mot_de_passe: str,
        ouvrir_smtp: Callable[[str], object] = smtplib.SMTP_SSL,
        ouvrir_imap: Callable[[str], object] = imaplib.IMAP4_SSL,
    ):
        self._identifiants = (adresse, mot_de_passe)
        self._ouvrir_smtp = ouvrir_smtp
        self._ouvrir_imap = ouvrir_imap
        self._smtp = None
        self._imap = None

    def __enter__(self) -> Boite:
        try:
            self._imap = self._ouvrir_imap(HOTE_IMAP)
            self._imap.login(*self._identifiants)
            self._imap.select("INBOX", readonly=True)
            self._smtp = self._ouvrir_smtp(HOTE_SMTP)
            self._smtp.login(*self._identifiants)
        except (imaplib.IMAP4.error, smtplib.SMTPException, OSError) as exc:
            self.__exit__()
            raise ErreurEnvoi(f"connexion à Gmail refusée : {exc}") from exc
        return self

    def a_repondu(self, adresse: str, depuis: date) -> bool:
        """Vrai si un message de `adresse` est arrivé depuis le premier envoi."""
        jour = f"{depuis.day:02d}-{_MOIS_IMAP[depuis.month - 1]}-{depuis.year}"
        statut, donnees = self._imap.search(None, "FROM", f'"{adresse}"', "SINCE", jour)
        if statut != "OK":
            raise ErreurEnvoi("recherche des réponses impossible")
        return bool(donnees and donnees[0].split())

    def envoyer(self, message: EmailMessage) -> None:
        try:
            refuses = self._smtp.send_message(message)
        except smtplib.SMTPException as exc:
            raise ErreurEnvoi(f"envoi refusé par Gmail : {exc}") from exc
        if refuses:
            raise ErreurEnvoi(f"adresse refusée par Gmail : {', '.join(refuses)}")

    def __exit__(self, *exc) -> None:
        for fermer in (
            lambda: self._smtp.quit(),
            lambda: self._imap.logout(),
        ):
            try:
                fermer()
            except Exception:  # fermeture au mieux : la connexion est peut-être déjà tombée
                pass
