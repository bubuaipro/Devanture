import pytest


def test_charge_les_metiers_de_la_phase_0(config):
    assert set(config.metiers) == {"coiffeur", "plombier"}
    assert ("shop", "hairdresser") in config.metier("coiffeur").osm_tags
    assert config.zone_iso == "FR-IDF"
    assert len(config.departements) == 8


def test_metier_inconnu_donne_un_message_clair(config):
    with pytest.raises(ValueError, match="coiffeur"):
        config.metier("boulanger")
