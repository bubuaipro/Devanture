"""Ligne de commande : `python -m devanture sourcer --metier coiffeur`.

Les sorties n'affichent que des compteurs : aucun nom ni e-mail de prospect dans les
logs (règle 9).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from devanture import base
from devanture.config import CONFIG_PAR_DEFAUT, charger_config
from devanture.sourcing import osm
from devanture.sourcing.dedoublonnage import dedoublonner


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="devanture")
    parser.add_argument("--config", type=Path, default=CONFIG_PAR_DEFAUT)
    sous = parser.add_subparsers(dest="commande", required=True)

    p_sourcer = sous.add_parser("sourcer", help="Chercher des entreprises dans OpenStreetMap")
    p_sourcer.add_argument("--metier", required=True, help="Clé d'un métier de config.toml")
    p_sourcer.set_defaults(fonction=commande_sourcer)

    args = parser.parse_args(argv)
    return args.fonction(args)


if __name__ == "__main__":
    raise SystemExit(main())
