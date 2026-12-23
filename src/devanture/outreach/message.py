"""Premier message proposant la maquette, en texte brut.

Pas d'IA ici : un gabarit fixe ne peut rien inventer (règle 6) et n'use pas les limites.
Texte brut uniquement : aucun pixel de suivi possible (règle 4). Le message dit qui
écrit, d'où vient l'adresse et comment refuser.
"""

from __future__ import annotations

from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from devanture.mockup.generation import GABARITS, Expediteur


@dataclass(frozen=True)
class Offre:
    prix: str
    detail: str = ""


def corps(
    *,
    nom: str,
    ville: str,
    url: str,
    expire_le: str,
    email: str,
    source_email: str,
    url_source_email: str,
    expediteur: Expediteur,
    offre: Offre,
    modele: str = "premier",
) -> str:
    env = Environment(
        loader=FileSystemLoader(GABARITS), undefined=StrictUndefined, keep_trailing_newline=True
    )
    return env.get_template(f"messages/{modele}.txt.j2").render(
        nom=nom,
        ville=ville,
        url=url,
        expire_le=expire_le,
        email=email,
        source_email=source_email,
        url_source_email=url_source_email,
        expediteur=expediteur,
        offre=offre,
    )


def construire(
    destinataire: str, nom: str, texte: str, expediteur: Expediteur, relance: bool = False
) -> EmailMessage:
    message = EmailMessage()
    message["From"] = formataddr((expediteur.nom, expediteur.email))
    message["To"] = destinataire
    sujet = f"Une proposition de site pour {nom}"
    message["Subject"] = f"Re : {sujet}" if relance else sujet
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid()
    message.set_content(texte)
    return message
