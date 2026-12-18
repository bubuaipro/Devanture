import pytest

from devanture.sourcing import osm


def test_requete_exige_email_et_exclut_site_et_marque(config):
    requete = osm.construire_requete(config.metier("coiffeur"), "FR-IDF")
    assert 'area["ISO3166-2"="FR-IDF"]' in requete
    assert '["shop"="hairdresser"]["email"]' in requete
    assert '["shop"="hairdresser"]["contact:email"]' in requete
    for exclu in ("website", "contact:website", "brand"):
        assert f'[!"{exclu}"]' in requete


def test_requete_couvre_tous_les_tags_du_metier(config):
    requete = osm.construire_requete(config.metier("plombier"), "FR-IDF")
    assert '["craft"="plumber"]' in requete
    assert '["craft"="hvac"]' in requete


def test_analyse_garde_les_commerces_avec_email_sans_site(config, reponse_overpass):
    candidats = osm.analyser_reponse(reponse_overpass, config.metier("coiffeur"))
    assert [c.cle for c in candidats] == ["osm:node/1", "osm:way/2"]
    assert candidats[1].valeur("email") == "bonjour@coupe.invalid"
    assert candidats[1].valeur("latitude") == "48.8"  # centre d'un bâtiment


def test_chaque_fait_a_sa_source(config, reponse_overpass):
    candidats = osm.analyser_reponse(reponse_overpass, config.metier("coiffeur"))
    salon = candidats[0]
    assert salon.valeur("code_postal") == "75000"
    assert salon.valeur("adresse") == "1 Rue Imaginaire"
    for fait in salon.faits:
        assert fait.source == "OpenStreetMap"
        assert fait.url_source == "https://www.openstreetmap.org/node/1"


def test_email_parasite_ecarte_et_adresses_multiples_separees(config, reponse_overpass):
    coupe = osm.analyser_reponse(reponse_overpass, config.metier("coiffeur"))[1]
    emails = [f.valeur for f in coupe.faits if f.champ == "email"]
    assert emails == ["bonjour@coupe.invalid"]


def test_reessaie_puis_bascule_sur_le_miroir():
    appels = []

    def poster(url, requete):
        appels.append(url)
        if url == "principal":
            raise TimeoutError("504")
        return {"elements": []}

    resultat = osm.interroger(
        "q", urls=("principal", "miroir"), poster=poster, attendre=lambda s: None
    )
    assert resultat == {"elements": []}
    assert appels == ["principal"] * 3 + ["miroir"]


def test_echec_total_leve_une_erreur_claire():
    def poster(url, requete):
        raise TimeoutError("504")

    with pytest.raises(RuntimeError, match="Overpass injoignable"):
        osm.interroger("q", urls=("a",), poster=poster, attendre=lambda s: None)


def test_sourcer_sans_reseau(config, reponse_overpass):
    candidats = osm.sourcer(config, "coiffeur", poster=lambda url, q: reponse_overpass)
    assert len(candidats) == 2
