import argparse
import json
from datetime import date
from pathlib import Path

import pytest

from devanture import __main__ as cli
from devanture import base
from devanture.mockup import publication

PROJET = "devanture-maquettes"
DOMAINE = "devanture-maquettes.pages.dev"


class FauxWrangler:
    """Imite Wrangler : garde les déploiements et note chaque commande."""

    def __init__(self, projet_existe=True, echec_deploy=False):
        self.projet_existe = projet_existe
        self.echec_deploy = echec_deploy
        self.deploiements = [{"Id": "ancien", "Deployment": "https://ancien1.x.pages.dev"}]
        self.commandes: list[list[str]] = []
        self.envoye: set[str] = set()

    def __call__(self, args):
        self.commandes.append(args)
        if args[:3] == ["pages", "project", "list"]:
            projets = [{"Project Name": PROJET, "Project Domains": DOMAINE}]
            return "▲ avertissement\n" + json.dumps(projets if self.projet_existe else [])
        if args[:3] == ["pages", "project", "create"]:
            self.projet_existe = True
            return ""
        if args[:2] == ["pages", "deploy"]:
            if self.echec_deploy:
                raise publication.ErreurPublication("réseau coupé")
            self.envoye = {p.name for p in Path(args[2]).iterdir()}
            self.deploiements.insert(0, {"Id": "neuf", "Deployment": "https://neuf2.x.pages.dev"})
            return "Deployment complete! Take a peek over at https://neuf2.x.pages.dev"
        if args[:3] == ["pages", "deployment", "list"]:
            return json.dumps(self.deploiements)
        if args[:3] == ["pages", "deployment", "delete"]:
            self.deploiements = [d for d in self.deploiements if d["Id"] != args[3]]
            return ""
        raise AssertionError(args)


def preparer(tmp_path):
    config = (Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8")
    for cle, valeur in {
        'base = "data/devanture.sqlite"': "base.sqlite",
        'site = "data/site"': "site",
        'publication = "data/publication"': "publication",
    }.items():
        nom = cle.split(" = ")[0]
        config = config.replace(cle, f'{nom} = "{(tmp_path / valeur).as_posix()}"')
    (tmp_path / "config.toml").write_text(config, encoding="utf-8")
    conn = base.ouvrir(tmp_path / "base.sqlite")
    for i, (jeton, expire) in enumerate(
        [("jetonvalable", "2027-01-20"), ("jetonexpire", "2026-12-21")], 1
    ):
        conn.execute(
            "INSERT INTO entreprises (id, cle, nom, metier, statut) VALUES (?, ?, ?, ?, ?)",
            (i, f"osm:node/{i}", f"Salon {i}", "coiffeur", base.MAQUETTE_PRETE),
        )
        base.enregistrer_maquette(conn, i, jeton, "2026-12-01", expire)
        dossier = tmp_path / "site" / jeton
        dossier.mkdir(parents=True)
        (dossier / "index.html").write_text("<html></html>", encoding="utf-8")
    conn.commit()
    return argparse.Namespace(config=tmp_path / "config.toml"), conn


def test_publie_les_valables_et_supprime_les_expirees(tmp_path, capsys):
    args, conn = preparer(tmp_path)
    faux = FauxWrangler()
    assert cli.commande_publier(args, faux, date(2026, 12, 21)) == 0

    assert faux.envoye == {"jetonvalable", "_headers", "robots.txt", "index.html"}
    assert not (tmp_path / "site" / "jetonexpire").exists()  # copie locale effacée aussi
    assert [d["Id"] for d in faux.deploiements] == ["neuf"]  # ancien déploiement effacé
    assert base.entreprise(conn, 1)["statut"] == base.EN_LIGNE
    assert base.entreprise(conn, 2)["statut"] == base.MAQUETTE_SUPPRIMEE
    url = conn.execute("SELECT url FROM maquettes WHERE entreprise_id = 1").fetchone()["url"]
    assert url == f"https://{DOMAINE}/jetonvalable/"
    assert url in capsys.readouterr().out


def test_retirer_sur_demande(tmp_path):
    args, conn = preparer(tmp_path)
    args.id = 1
    faux = FauxWrangler()
    assert cli.commande_retirer(args, faux, date(2026, 12, 21)) == 0
    assert "jetonvalable" not in faux.envoye
    assert base.entreprise(conn, 1)["statut"] == base.MAQUETTE_SUPPRIMEE


def test_echec_d_envoi_ne_supprime_rien(tmp_path, capsys):
    args, conn = preparer(tmp_path)
    assert cli.commande_publier(args, FauxWrangler(echec_deploy=True), date(2026, 12, 21)) == 11
    assert (tmp_path / "site" / "jetonexpire").exists()
    assert base.entreprise(conn, 1)["statut"] == base.MAQUETTE_PRETE
    assert "réseau coupé" in capsys.readouterr().out


def test_cree_un_vrai_projet_pages_au_premier_envoi(tmp_path):
    faux = FauxWrangler(projet_existe=False)
    publication.assembler(tmp_path / "site", tmp_path / "pub", [])
    assert publication.deployer(tmp_path / "pub", PROJET, faux) == DOMAINE
    creation = next(c for c in faux.commandes if c[:3] == ["pages", "project", "create"])
    assert "--force" in creation  # sinon Wrangler créerait un projet Workers


def test_n_efface_rien_si_le_nouveau_deploiement_est_introuvable(tmp_path):
    faux = FauxWrangler()
    publication.assembler(tmp_path / "site", tmp_path / "pub", [])
    original = faux.__call__

    def sans_adresse(args):
        sortie = original(args)
        return "Deployment complete!" if args[:2] == ["pages", "deploy"] else sortie

    with pytest.raises(publication.ErreurPublication, match="à la main"):
        publication.deployer(tmp_path / "pub", PROJET, sans_adresse)
    assert not any(c[:3] == ["pages", "deployment", "delete"] for c in faux.commandes)
