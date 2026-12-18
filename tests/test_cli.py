from pathlib import Path

from devanture import __main__ as cli
from devanture.sourcing import osm


def test_sourcer_enregistre_et_n_affiche_aucune_donnee_personnelle(
    tmp_path, monkeypatch, capsys, reponse_overpass
):
    config = (Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8")
    chemin_base = tmp_path / "base.sqlite"
    config = config.replace('base = "data/devanture.sqlite"', f'base = "{chemin_base}"')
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
    config = config.replace('base = "data/devanture.sqlite"', f'base = "{tmp_path / "b.sqlite"}"')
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
    config = config.replace('base = "data/devanture.sqlite"', f'base = "{tmp_path / "b.sqlite"}"')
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
