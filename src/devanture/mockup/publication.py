"""Mise en ligne des maquettes sur Cloudflare Pages, avec Wrangler (gratuit, sans clé API).

Chaque publication envoie un dossier propre qui ne contient que les maquettes encore
valables : une maquette expirée ou retirée disparaît du site à la publication suivante.
Cloudflare garde aussi chaque ancien déploiement à sa propre adresse ; on les supprime
tous sauf le dernier, sinon une maquette retirée resterait lisible (règle 8).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from devanture.mockup import generation

# Version majeure figée : une mise à jour de Wrangler ne change pas les commandes en douce.
WRANGLER = "wrangler@4"

Executer = Callable[[list[str]], str]


class ErreurPublication(RuntimeError):
    pass


def executer_wrangler(arguments: list[str]) -> str:
    """Lance `npx wrangler …` et renvoie sa sortie ; erreur claire si Node manque."""
    # Sous Windows, « npx » seul peut désigner le script PowerShell, bloqué par défaut.
    npx = shutil.which("npx.cmd") or shutil.which("npx")
    if npx is None:
        raise ErreurPublication("npx introuvable : installe Node.js (https://nodejs.org).")
    resultat = subprocess.run(
        [npx, "--yes", WRANGLER, *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if resultat.returncode != 0:
        raise ErreurPublication(resultat.stderr.strip() or resultat.stdout.strip())
    return resultat.stdout


def _json(sortie: str) -> list[dict]:
    """Wrangler peut écrire des avertissements avant le JSON : on ne garde que la liste."""
    debut, fin = sortie.find("["), sortie.rfind("]")
    if debut < 0 or fin < debut:
        raise ErreurPublication(f"Réponse de Wrangler illisible : {sortie[:200]}")
    return json.loads(sortie[debut : fin + 1])


def assembler(site: Path, cible: Path, jetons: list[str]) -> None:
    """Copie dans `cible` les seules maquettes à publier, plus les fichiers communs."""
    if cible.exists():
        shutil.rmtree(cible)
    generation.preparer_site(cible)
    for jeton in jetons:
        source = site / jeton
        if not (source / "index.html").exists():
            raise ErreurPublication(f"Maquette {jeton} absente de {site}.")
        shutil.copytree(source, cible / jeton)


def domaine(projet: str, executer: Executer) -> str | None:
    """Adresse « *.pages.dev » du projet, ou None s'il n'existe pas encore."""
    for ligne in _json(executer(["pages", "project", "list", "--json"])):
        if ligne.get("Project Name") == projet:
            domaines = [d.strip() for d in ligne.get("Project Domains", "").split(",")]
            return next((d for d in domaines if d.endswith(".pages.dev")), domaines[0])
    return None


def deployer(cible: Path, projet: str, executer: Executer = executer_wrangler) -> str:
    """Publie `cible`, efface les anciens déploiements et renvoie le domaine du site."""
    adresse = domaine(projet, executer)
    if adresse is None:
        # --force : crée un vrai projet Pages (sans lui, Wrangler lancé par un agent
        # créerait un projet Workers à la place).
        executer(["pages", "project", "create", projet, "--production-branch", "main", "--force"])
        adresse = domaine(projet, executer)
        if adresse is None:
            raise ErreurPublication(f"Projet {projet} introuvable après sa création.")
    sortie = executer(
        [
            "pages",
            "deploy",
            str(cible),
            "--project-name",
            projet,
            "--branch",
            "main",
            "--commit-dirty=true",
        ]
    )
    deploiements = _json(
        executer(
            [
                "pages",
                "deployment",
                "list",
                "--project-name",
                projet,
                "--environment",
                "production",
                "--json",
            ]
        )
    )
    # Le nouveau déploiement est celui dont l'adresse figure dans la sortie de `deploy`.
    # Sans certitude, on n'efface rien : « --force » pourrait supprimer le site en ligne.
    nouveaux = [d for d in deploiements if d.get("Deployment") and d["Deployment"] in sortie]
    if len(nouveaux) != 1:
        raise ErreurPublication(
            "Site publié, mais nouveau déploiement non identifié : anciens déploiements "
            "à supprimer à la main dans le tableau de bord Cloudflare."
        )
    for ancien in deploiements:
        if ancien is nouveaux[0]:
            continue
        executer(
            ["pages", "deployment", "delete", ancien["Id"], "--project-name", projet, "--force"]
        )
    return adresse
