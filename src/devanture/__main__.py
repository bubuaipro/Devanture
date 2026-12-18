"""Ligne de commande : `python -m devanture sourcer --metier coiffeur`.

Les sorties n'affichent que des compteurs : aucun nom ni e-mail de prospect dans les
logs (règle 9).
"""

from __future__ import annotations

import argparse
import time
from collections import Counter
from pathlib import Path

from devanture import base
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
    for i, candidat in enumerate(candidats):
        if i:  # au plus N requêtes par seconde (config.toml)
            attendre(1 / config.requetes_par_seconde)
        resultat = verifier(candidat, config.metier(candidat.metier))
        candidat.faits = resultat.faits
        base.enregistrer_verification(
            conn, candidat, resultat.statut, resultat.motif, resultat.email_contact
        )
        bilan[resultat.statut] += 1
        if resultat.motif:
            # Motif sans le nom de domaine, pour n'afficher aucune donnée de prospect.
            motifs[
                resultat.motif.split(" : ")[-1] if " : " in resultat.motif else resultat.motif
            ] += 1
    conn.close()
    print(
        f"{len(candidats)} entreprises vérifiées : "
        + (", ".join(f"{n} {s}" for s, n in bilan.most_common()) or "aucune")
    )
    for motif, n in motifs.most_common():
        print(f"  {n} × {motif}")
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

    args = parser.parse_args(argv)
    return args.fonction(args)


if __name__ == "__main__":
    raise SystemExit(main())
