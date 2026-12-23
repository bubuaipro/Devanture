import pytest


def test_charge_les_metiers(config):
    assert {"coiffeur", "plombier", "esthetique", "fleuriste", "electricien", "serrurier"} == set(
        config.metiers
    )
    for metier in config.metiers.values():  # chaque métier a une mise en page connue
        assert metier.famille in config.identites and metier.naf and metier.osm_tags
    assert ("shop", "hairdresser") in config.metier("coiffeur").osm_tags
    assert config.zone_iso == "FR-IDF"
    assert len(config.departements) == 8


def test_metier_inconnu_donne_un_message_clair(config):
    with pytest.raises(ValueError, match="coiffeur"):
        config.metier("boulanger")
