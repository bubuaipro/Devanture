"""Ligne de commande : `python -m devanture sourcer --metier coiffeur`.

Les sorties n'affichent que des compteurs : aucun nom ni e-mail de prospect dans les
logs (règle 9).
"""

from __future__ import annotations

import argparse
import time
from collections import Counter
from pathlib import Path

import requests

from devanture import base
from devanture.ai import claude
from devanture.brief import controles, fiche
from devanture.config import CONFIG_PAR_DEFAUT, charger_config
from devanture.sourcing import osm
from devanture.sourcing.dedoublonnage import dedoublonner
from devanture.verify import domaines
from devanture.verify.verification import verifier


def commande_sourcer(args: argparse.Namespace) -> int:
    config = charger_config(args.config)
    candidats = dedoublonner(osm.sourcer(config, args.metier))
    conn = base.ouvrir(config.chemin_base)
    nouveaux = sum(base.enregistrer_candidat(conn, c) for c in candidats)
    conn.close()
    print(
        f"{len(candidats)} candidats « {args.metier} » trouvés dans OpenStreetMap, "
        f"dont {nouveaux} nouveaux, enregistrés dans {config.chemin_base}."
    )
    return 0


def commande_verifier(args: argparse.Namespace, attendre=time.sleep) -> int:
    config = charger_config(args.config)
    if not domaines.dns_disponible():
        print("Le DNS ne répond pas : impossible de chercher les domaines. Rien n'a été vérifié.")
        return 5
    conn = base.ouvrir(config.chemin_base)
    statuts = [base.SOURCEE, base.A_VERIFIER] if args.revoir else [base.SOURCEE]
    candidats = [c for s in statuts for c in base.charger(conn, s, args.metier)]
    bilan: Counter[str] = Counter()
    motifs: Counter[str] = Counter()
    derniere_erreur = ""
    for i, candidat in enumerate(candidats):
        if i:  # au plus N requêtes par seconde (config.toml)
            attendre(1 / config.requetes_par_seconde)
        try:
            resultat = verifier(candidat, config.metier(candidat.metier))
        except requests.RequestException as exc:
            # Panne réseau passagère : l'entreprise garde son statut, on la refera.
            bilan["erreur réseau, à relancer"] += 1
            derniere_erreur = type(exc).__name__
            continue
        candidat.faits = resultat.faits
        base.enregistrer_verification(
            conn, candidat, resultat.statut, resultat.motif, resultat.email_contact
        )
        bilan[resultat.statut] += 1
        if resultat.motif:
            # Motif sans le nom de domaine, pour n'afficher aucune donnée de prospect.
            motifs[_motif_anonyme(resultat.motif)] += 1
    conn.close()
    print(
        f"{len(candidats)} entreprises examinées : "
        + (", ".join(f"{n} {s}" for s, n in bilan.most_common()) or "aucune")
    )
    for motif, n in motifs.most_common():
        print(f"  {n} × {motif}")
    if derniere_erreur:
        print(f"Dernière erreur réseau : {derniere_erreur}. Relance la commande plus tard.")
    return 0


def _motif_anonyme(motif: str) -> str:
    """« le domaine x.fr existe : site possible » -> « site possible » (aucun nom affiché)."""
    return motif.split(" : ")[-1]


def commande_bilan(args: argparse.Namespace) -> int:
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    lignes = conn.execute(
        "SELECT metier, statut, motif FROM entreprises ORDER BY metier, statut"
    ).fetchall()
    conn.close()
    par_statut = Counter((m, s) for m, s, _ in lignes)
    par_motif = Counter((m, s, _motif_anonyme(motif)) for m, s, motif in lignes if motif)
    for (metier, statut), n in sorted(par_statut.items()):
        print(f"{metier} : {n} {statut}")
        for (m, s, motif), k in par_motif.most_common():
            if (m, s) == (metier, statut):
                print(f"  {k} × {motif}")
    return 0


def commande_lancer(args: argparse.Namespace) -> int:
    """Enchaîne sourcer, verifier --revoir et bilan pour les métiers demandés."""
    config = charger_config(args.config)
    metiers = [args.metier] if args.metier else sorted(config.metiers)
    for metier in metiers:
        print(f"== Sourcing : {metier}")
        try:
            commande_sourcer(argparse.Namespace(config=args.config, metier=metier))
        except Exception as exc:  # Overpass souvent saturé : on vérifie quand même
            print(f"Sourcing impossible ({type(exc).__name__}) : on garde la base actuelle.")
    print("== Vérification")
    code = commande_verifier(
        argparse.Namespace(config=args.config, metier=args.metier, revoir=True)
    )
    if code:
        return code
    print("== Bilan")
    return commande_bilan(argparse.Namespace(config=args.config))


def commande_fiche(args: argparse.Namespace, executer=None) -> int:
    """Fiche de l'entreprise demandée, ou de la première « vérifiée »."""
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    ligne = (
        base.entreprise(conn, args.id) if args.id else base.premiere_au_statut(conn, base.VERIFIEE)
    )
    if ligne is None:
        print("Aucune entreprise à traiter.")
        return 0
    if ligne["statut"] not in (base.VERIFIEE, base.FICHE_PRETE):
        print(f"Entreprise n° {ligne['id']} au statut « {ligne['statut']} » : pas de fiche.")
        return 6

    faits = base.faits_de(conn, ligne["id"])
    nouvelle = fiche.construire(ligne["id"], ligne["metier"], faits)
    prompt = claude.consigne(
        "consigne_fiche.md",
        metier=config.metier(ligne["metier"]).libelle,
        nom=nouvelle["faits"]["nom"]["valeur"],
        ville=nouvelle["faits"].get("ville", {}).get("valeur", "à compléter"),
        familles=", ".join(config.familles),
    )
    for essai in (1, 2):  # un second essai si l'IA ne respecte pas les contrôles
        try:
            editorial = claude.demander_json(prompt, claude.SCHEMA_EDITORIAL, executer)
        except claude.ErreurClaude as exc:
            # Limite Pro atteinte ou Claude Code absent : on s'arrête, la base est intacte.
            print(f"Fiche non créée : {exc}")
            return 8
        erreurs = controles.erreurs_editorial(editorial, config.familles)
        if not erreurs:
            break
        print(f"Essai {essai} refusé : {'; '.join(erreurs)}")
        prompt += "\n\nTa réponse précédente a été refusée : " + "; ".join(erreurs)
    else:
        print("Fiche refusée deux fois : rien n'a été enregistré.")
        return 7

    nouvelle["editorial"] = editorial
    chemin = fiche.ecrire(nouvelle, config.chemin_dossiers)
    base.changer_statut(conn, ligne["id"], base.FICHE_PRETE)
    conn.close()
    print(
        f"Fiche de l'entreprise n° {ligne['id']} écrite dans {chemin} : "
        f"{len(nouvelle['faits'])} faits sourcés, {len(nouvelle['a_completer'])} à compléter."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="devanture")
    parser.add_argument("--config", type=Path, default=CONFIG_PAR_DEFAUT)
    sous = parser.add_subparsers(dest="commande", required=True)

    p_sourcer = sous.add_parser("sourcer", help="Chercher des entreprises dans OpenStreetMap")
    p_sourcer.add_argument("--metier", required=True, help="Clé d'un métier de config.toml")
    p_sourcer.set_defaults(fonction=commande_sourcer)

    p_verifier = sous.add_parser("verifier", help="Vérifier les entreprises sourcées")
    p_verifier.add_argument("--metier", help="Limiter à un métier de config.toml")
    p_verifier.add_argument(
        "--revoir", action="store_true", help="Revérifier aussi les entreprises « à vérifier »"
    )
    p_verifier.set_defaults(fonction=commande_verifier)

    p_bilan = sous.add_parser("bilan", help="Compter les entreprises par statut et motif")
    p_bilan.set_defaults(fonction=commande_bilan)

    p_lancer = sous.add_parser("lancer", help="Tout enchaîner : sourcer, vérifier, bilan")
    p_lancer.add_argument("--metier", help="Un seul métier (par défaut : tous)")
    p_lancer.set_defaults(fonction=commande_lancer)

    p_fiche = sous.add_parser("fiche", help="Préparer la fiche d'une entreprise vérifiée")
    p_fiche.add_argument("--id", type=int, help="Numéro de l'entreprise (par défaut : la suivante)")
    p_fiche.set_defaults(fonction=commande_fiche)

    args = parser.parse_args(argv)
    return args.fonction(args)


if __name__ == "__main__":
    raise SystemExit(main())
