"""Appel à Claude Code (`claude -p`) avec l'abonnement Pro.

Règle 10 : jamais de clé API. Si ANTHROPIC_API_KEY est définie, Claude Code facturerait
l'API au lieu de l'abonnement : on refuse de lancer.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

DOSSIER = Path(__file__).parent

SCHEMA_EDITORIAL = {
    "type": "object",
    "properties": {
        "famille": {"type": "string"},
        "palette": {
            "type": "object",
            "properties": {
                "fond": {"type": "string"},
                "texte": {"type": "string"},
                "accent": {"type": "string"},
            },
            "required": ["fond", "texte", "accent"],
        },
        "typographies": {
            "type": "object",
            "properties": {"titre": {"type": "string"}, "texte": {"type": "string"}},
            "required": ["titre", "texte"],
        },
        "titre": {"type": "string"},
        "sous_titre": {"type": "string"},
        "appel_action": {"type": "string"},
        "justification": {"type": "string"},
    },
    "required": ["famille", "palette", "typographies", "titre", "sous_titre", "appel_action"],
}


class ErreurClaude(RuntimeError):
    pass


Executer = Callable[[list[str]], str]


def _executer(commande: list[str]) -> str:
    resultat = subprocess.run(
        commande, capture_output=True, text=True, encoding="utf-8", timeout=300
    )
    if resultat.returncode != 0:
        raise ErreurClaude(f"claude a échoué (code {resultat.returncode})")
    return resultat.stdout


def consigne(nom_fichier: str, **valeurs: str) -> str:
    return (DOSSIER / nom_fichier).read_text(encoding="utf-8").format(**valeurs)


def demander_json(prompt: str, schema: dict, executer: Executer | None = None) -> dict:
    """Pose la question à Claude Code et renvoie sa réponse structurée."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        raise ErreurClaude(
            "ANTHROPIC_API_KEY est définie : retire-la, sinon l'API serait facturée (règle 10)."
        )
    if executer is None:
        if not shutil.which("claude"):
            raise ErreurClaude("Claude Code (commande « claude ») est introuvable.")
        executer = _executer
    programme = shutil.which("claude") or "claude"
    sortie = executer(
        [
            programme,
            "-p",
            prompt,
            "--output-format",
            "json",
            "--json-schema",
            json.dumps(schema),
            "--tools",
            "",
            "--no-session-persistence",
        ]
    )
    try:
        enveloppe = json.loads(sortie)
    except json.JSONDecodeError as exc:
        raise ErreurClaude("réponse de Claude Code illisible") from exc
    if enveloppe.get("is_error"):
        # Souvent la limite de l'abonnement : on s'arrête, l'état est déjà en base.
        raise ErreurClaude(f"Claude Code a renvoyé une erreur : {enveloppe.get('result', '')}")
    if isinstance(enveloppe.get("structured_output"), dict):
        return enveloppe["structured_output"]
    try:
        return json.loads(enveloppe.get("result", ""))
    except json.JSONDecodeError as exc:
        raise ErreurClaude("Claude Code n'a pas renvoyé de JSON") from exc
