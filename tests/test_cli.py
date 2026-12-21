from pathlib import Path

from devanture import __main__ as cli
from devanture.sourcing import osm


def test_sourcer_enregistre_et_n_affiche_aucune_donnee_personnelle(
    tmp_path, monkeypatch, capsys, reponse_overpass
):
    config = (Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8")
    chemin_base = tmp_path / "base.sqlite"
    config = config.replace('base = "data/devanture.sqlite"', f'base = "{chemin_base.as_posix()}"')
    (tmp_path / "config.toml").write_text(config, encoding="utf-8")
    monkeypatch.setattr(osm, "_poster", lambda url, q: reponse_overpass)

    for _ in range(2):  # deux lancements : aucun doublon
        assert (
            cli.main(["--config", str(tmp_path / "config.toml"), "sourcer", "--metier", "coiffeur"])
            == 0
        )

    sortie = capsys.readouterr().out
    assert "dont 0 nouveaux" in sortie
    assert "@" not in sortie and "Salon Fictif" not in sortie
    assert chemin_base.exists()


def test_verifier_n_affiche_que_des_compteurs(tmp_path, monkeypatch, capsys, reponse_overpass):
    from devanture.verify import domaines, recherche_entreprises

    config = (Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8")
    config = config.replace(
        'base = "data/devanture.sqlite"', f'base = "{(tmp_path / "b.sqlite").as_posix()}"'
    )
    (tmp_path / "config.toml").write_text(config, encoding="utf-8")
    monkeypatch.setattr(osm, "_poster", lambda url, q: reponse_overpass)
    monkeypatch.setattr(recherche_entreprises, "_chercher", lambda c, p: {"results": []})
    monkeypatch.setattr(domaines, "_resout", lambda d: d == "data.gouv.fr")
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)

    args = ["--config", str(tmp_path / "config.toml")]
    cli.main([*args, "sourcer", "--metier", "coiffeur"])
    capsys.readouterr()
    assert cli.main([*args, "verifier"]) == 0
    sortie = capsys.readouterr().out
    assert "2 entreprises examinées : 2 à vérifier" in sortie
    assert "@" not in sortie and "Salon Fictif" not in sortie


def test_verifier_s_arrete_si_le_dns_ne_repond_pas(monkeypatch, capsys):
    from devanture.verify import domaines

    monkeypatch.setattr(domaines, "_resout", lambda d: False)
    config = str(Path(__file__).parent.parent / "config.toml")
    assert cli.main(["--config", config, "verifier"]) == 5
    assert "DNS" in capsys.readouterr().out


def _preparer(tmp_path, monkeypatch, reponse_overpass):
    from devanture.verify import domaines

    config = (Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8")
    config = config.replace(
        'base = "data/devanture.sqlite"', f'base = "{(tmp_path / "b.sqlite").as_posix()}"'
    )
    config = config.replace(
        'dossiers = "data/dossiers"', f'dossiers = "{(tmp_path / "dossiers").as_posix()}"'
    )
    config = config.replace('site = "data/site"', f'site = "{(tmp_path / "site").as_posix()}"')
    (tmp_path / "config.toml").write_text(config, encoding="utf-8")
    monkeypatch.setattr(osm, "_poster", lambda url, q: reponse_overpass)
    monkeypatch.setattr(domaines, "_resout", lambda d: d == "data.gouv.fr")
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    args = ["--config", str(tmp_path / "config.toml")]
    cli.main([*args, "sourcer", "--metier", "coiffeur"])
    return args


def test_une_panne_reseau_laisse_l_entreprise_a_refaire(
    tmp_path, monkeypatch, capsys, reponse_overpass
):
    import requests

    from devanture.verify import recherche_entreprises

    args = _preparer(tmp_path, monkeypatch, reponse_overpass)

    def en_panne(chemin, parametres):
        raise requests.ConnectionError("coupé")

    monkeypatch.setattr(recherche_entreprises, "_chercher", en_panne)
    capsys.readouterr()
    assert cli.main([*args, "verifier"]) == 0
    sortie = capsys.readouterr().out
    assert "2 erreur réseau, à relancer" in sortie
    assert "ConnectionError" in sortie

    cli.main([*args, "bilan"])
    bilan = capsys.readouterr().out
    assert "coiffeur : 2 sourcée" in bilan  # seront refaites au prochain lancement


def test_bilan_n_affiche_aucun_nom(tmp_path, monkeypatch, capsys, reponse_overpass):
    from devanture.verify import recherche_entreprises

    args = _preparer(tmp_path, monkeypatch, reponse_overpass)
    monkeypatch.setattr(recherche_entreprises, "_chercher", lambda c, p: {"results": []})
    cli.main([*args, "verifier"])
    capsys.readouterr()
    assert cli.main([*args, "bilan"]) == 0
    sortie = capsys.readouterr().out
    assert "coiffeur : 2 à vérifier" in sortie
    assert "@" not in sortie and "Salon Fictif" not in sortie


def test_lancer_enchaine_tout_meme_si_overpass_est_en_panne(
    tmp_path, monkeypatch, capsys, reponse_overpass
):
    from devanture.verify import recherche_entreprises

    args = _preparer(tmp_path, monkeypatch, reponse_overpass)  # base déjà remplie

    def overpass_en_panne(url, q):
        raise TimeoutError("504")

    monkeypatch.setattr(osm, "_poster", overpass_en_panne)
    monkeypatch.setattr(osm.time, "sleep", lambda s: None)
    monkeypatch.setattr(recherche_entreprises, "_chercher", lambda c, p: {"results": []})
    capsys.readouterr()
    assert cli.main([*args, "lancer", "--metier", "coiffeur"]) == 0
    sortie = capsys.readouterr().out
    assert "Sourcing impossible (RuntimeError)" in sortie
    assert "2 entreprises examinées" in sortie
    assert "coiffeur : 2 à vérifier" in sortie


def test_fiche_de_bout_en_bout(tmp_path, monkeypatch, capsys, reponse_overpass):
    import json

    from devanture import base
    from devanture.config import charger_config

    _preparer(tmp_path, monkeypatch, reponse_overpass)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config = charger_config(tmp_path / "config.toml")
    conn = base.ouvrir(config.chemin_base)
    base.changer_statut(conn, 1, base.VERIFIEE)

    reponses = iter(
        [
            {"famille": "commerce-de-quartier", "titre": "Le meilleur salon"},  # refusée
            {
                "famille": "commerce-de-quartier",
                "palette": {"fond": "#ffffff", "texte": "#1a1a1a", "accent": "#8a3b12"},
                "typographies": {"titre": "Fraunces", "texte": "Inter"},
                "titre": "Votre coiffeur de quartier",
                "sous_titre": "Sur rendez-vous.",
                "appel_action": "Appeler le salon",
            },
        ]
    )

    def executer(commande):
        return json.dumps({"is_error": False, "structured_output": next(reponses)})

    namespace = cli.argparse.Namespace(config=tmp_path / "config.toml", id=None)
    capsys.readouterr()
    assert cli.commande_fiche(namespace, executer) == 0
    sortie = capsys.readouterr().out
    assert "Essai 1 refusé" in sortie
    ecrite = json.loads((config.chemin_dossiers / "1" / "fiche.json").read_text("utf-8"))
    assert ecrite["editorial"]["titre"] == "Votre coiffeur de quartier"
    assert base.entreprise(conn, 1)["statut"] == base.FICHE_PRETE


def test_fiche_sans_claude_code_donne_un_message_clair(
    tmp_path, monkeypatch, capsys, reponse_overpass
):
    from devanture import base
    from devanture.ai import claude
    from devanture.config import charger_config

    _preparer(tmp_path, monkeypatch, reponse_overpass)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(claude.shutil, "which", lambda nom: None)
    config = charger_config(tmp_path / "config.toml")
    conn = base.ouvrir(config.chemin_base)
    base.changer_statut(conn, 1, base.VERIFIEE)
    namespace = cli.argparse.Namespace(config=tmp_path / "config.toml", id=None)
    capsys.readouterr()
    assert cli.commande_fiche(namespace) == 8
    assert "introuvable" in capsys.readouterr().out
    assert base.entreprise(conn, 1)["statut"] == base.VERIFIEE


def test_maquette_de_bout_en_bout(tmp_path, monkeypatch, capsys, reponse_overpass):
    import json
    from datetime import date

    from devanture import base
    from devanture.brief import fiche
    from devanture.config import charger_config
    from devanture.mockup import polices

    _preparer(tmp_path, monkeypatch, reponse_overpass)
    config = charger_config(tmp_path / "config.toml")
    conn = base.ouvrir(config.chemin_base)
    namespace = cli.argparse.Namespace(config=tmp_path / "config.toml", id=None)

    monkeypatch.setattr(cli, "load_dotenv", lambda: None)
    monkeypatch.delenv("DEVANTURE_EXPEDITEUR_NOM", raising=False)
    assert cli.commande_maquette(namespace) == 9  # pas d'expéditeur : refus (règle 8)

    monkeypatch.setenv("DEVANTURE_EXPEDITEUR_NOM", "Prénom Fictif")
    monkeypatch.setenv("DEVANTURE_EXPEDITEUR_EMAIL", "expediteur@exemple.invalid")
    monkeypatch.setattr(polices, "preparer", lambda *a, **k: "")
    nouvelle = fiche.construire(1, "coiffeur", base.faits_de(conn, 1))
    nouvelle["editorial"] = {
        "famille": "commerce-de-quartier",
        "palette": {"fond": "#faf6f0", "texte": "#23302b", "accent": "#a3452c"},
        "typographies": {"titre": "Fraunces", "texte": "Figtree"},
        "titre": "Votre salon de coiffure",
        "sous_titre": "Sur rendez-vous.",
        "appel_action": "Appeler le salon",
    }
    fiche.ecrire(nouvelle, config.chemin_dossiers)
    base.changer_statut(conn, 1, base.FICHE_PRETE)

    capsys.readouterr()
    assert cli.commande_maquette(namespace, date(2026, 12, 18)) == 0
    assert "Contrôles passés" in capsys.readouterr().out
    jeton = base.jeton_maquette(conn, 1)
    assert (config.chemin_site / jeton / "index.html").exists()
    assert base.entreprise(conn, 1)["statut"] == base.MAQUETTE_PRETE

    # Regénérer garde la même adresse.
    assert cli.commande_maquette(cli.argparse.Namespace(config=namespace.config, id=1)) == 0
    assert base.jeton_maquette(conn, 1) == jeton
    assert json.loads(fiche.chemin_fiche(config.chemin_dossiers, 1).read_text("utf-8"))


def test_maquette_avec_photo_de_bout_en_bout(tmp_path, monkeypatch, capsys, reponse_overpass):
    from datetime import date

    from devanture import base
    from devanture.brief import fiche
    from devanture.config import charger_config
    from devanture.mockup import polices

    _preparer(tmp_path, monkeypatch, reponse_overpass)
    texte = (tmp_path / "config.toml").read_text(encoding="utf-8")
    texte = texte.replace(
        'photos = "assets/photos"', f'photos = "{(tmp_path / "photos").as_posix()}"'
    )
    (tmp_path / "config.toml").write_text(texte, encoding="utf-8")
    dossier = tmp_path / "photos" / "coiffeur"
    dossier.mkdir(parents=True)
    (dossier / "photo.toml").write_text(
        'auteur = "user123"\nsource = "Unsplash"\nurl_source = "https://unsplash.com/x"\n'
        'licence = "Licence Unsplash"\nalt = "Ciseaux"\nratio = [16, 9]\n'
        '[fichiers]\n800 = "a-800.webp"\n1600 = "a-1600.webp"\n',
        encoding="utf-8",
    )
    for nom in ("a-800.webp", "a-1600.webp"):
        (dossier / nom).write_bytes(b"0" * 100)

    config = charger_config(tmp_path / "config.toml")
    conn = base.ouvrir(config.chemin_base)
    monkeypatch.setattr(cli, "load_dotenv", lambda: None)
    monkeypatch.setenv("DEVANTURE_EXPEDITEUR_NOM", "Prénom Fictif")
    monkeypatch.setenv("DEVANTURE_EXPEDITEUR_EMAIL", "expediteur@exemple.invalid")
    monkeypatch.setattr(polices, "preparer", lambda *a, **k: "")
    nouvelle = fiche.construire(1, "coiffeur", base.faits_de(conn, 1))
    nouvelle["editorial"] = {
        "famille": "commerce-de-quartier",
        "palette": {"fond": "#faf6f0", "texte": "#23302b", "accent": "#a3452c"},
        "typographies": {"titre": "Fraunces", "texte": "Figtree"},
        "titre": "Votre salon de coiffure",
        "sous_titre": "Sur rendez-vous.",
        "appel_action": "Appeler le salon",
    }
    fiche.ecrire(nouvelle, config.chemin_dossiers)
    base.changer_statut(conn, 1, base.FICHE_PRETE)

    namespace = cli.argparse.Namespace(config=tmp_path / "config.toml", id=None)
    capsys.readouterr()
    assert cli.commande_maquette(namespace, date(2026, 12, 18)) == 0, capsys.readouterr().out
    jeton = base.jeton_maquette(conn, 1)
    assert (config.chemin_site / jeton / "photos" / "a-1600.webp").exists()
    assert "user123" in (config.chemin_site / jeton / "index.html").read_text("utf-8")
