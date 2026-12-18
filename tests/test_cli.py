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
