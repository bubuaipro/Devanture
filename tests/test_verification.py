"""Vérification, sans réseau : l'API et le DNS sont remplacés par des faux."""

import pytest

from devanture.base import A_VERIFIER, EXCLUE, VERIFIEE
from devanture.modeles import Candidat, Fait
from devanture.verify import adresses, domaines
from devanture.verify.verification import verifier


def candidat(
    emails=("contact@gmail.com",),
    code_postal="75000",
    nom="Salon Fictif",
    position=False,
    adresse="",
):
    faits = [Fait("email", e, "OpenStreetMap", "u") for e in emails]
    if code_postal:
        faits.append(Fait("code_postal", code_postal, "OpenStreetMap", "u"))
    if position:
        faits += [
            Fait("latitude", "48.85", "OpenStreetMap", "u"),
            Fait("longitude", "2.35", "OpenStreetMap", "u"),
        ]
    faits.append(Fait("ville", "Paris", "OpenStreetMap", "u"))
    if adresse:
        faits.append(Fait("adresse", adresse, "OpenStreetMap", "u"))
    return Candidat("osm:node/1", nom, "coiffeur", faits)


def resultat_api(siren="000000001", nom="SALON FICTIF", **autres):
    r = {
        "siren": siren,
        "nom_complet": nom,
        "nature_juridique": "5499",
        "etat_administratif": "A",
        "statut_diffusion": "O",
        "opposition_diffusion_commerciale": False,
        "activite_principale": "96.02A",
        "siege": {"code_postal": "75000", "liste_enseignes": None},
        "matching_etablissements": [],
        "dirigeants": [],
        "complements": {"est_entrepreneur_individuel": False},
    }
    r.update(autres)
    return r


def api(*resultats):
    return lambda chemin, parametres: {"results": list(resultats)}


AUCUN_DOMAINE = lambda d: False  # noqa: E731


@pytest.fixture
def v(config):
    def _v(c, *resultats, resoudre=AUCUN_DOMAINE):
        return verifier(c, config.metier("coiffeur"), api(*resultats), resoudre)

    return _v


def test_cas_nominal(v):
    r = v(candidat(), resultat_api())
    assert r.statut == VERIFIEE
    assert r.email_contact == "contact@gmail.com"
    assert {f.champ for f in r.faits} == {"siren", "nom_officiel", "naf"}
    assert all(f.url_source.endswith("/000000001") for f in r.faits)


def test_sans_code_postal_ni_position(v):
    assert v(candidat(code_postal=""), resultat_api()).statut == A_VERIFIER


def test_sans_code_postal_cherche_autour_de_la_position(config):
    appels = []

    def chercher(chemin, parametres):
        appels.append((chemin, parametres))
        return {"results": [resultat_api(), resultat_api("2", nom="VOISIN SANS RAPPORT")]}

    r = verifier(
        candidat(code_postal="", position=True), config.metier("coiffeur"), chercher, AUCUN_DOMAINE
    )
    assert r.statut == VERIFIEE
    chemin, parametres = appels[0]
    assert chemin == "near_point"
    assert parametres["activite_principale"] == "96.02A"
    assert "q" not in parametres  # refusé par l'API géographique


def test_nom_avec_tiret_correspond(v):
    assert v(candidat(nom="PDS Pro"), resultat_api(nom="PDS-PRO")).statut == VERIFIEE


def test_introuvable_ou_ambigu(v):
    assert v(candidat()).statut == A_VERIFIER
    deux = v(candidat(), resultat_api("1"), resultat_api("2"))
    assert (deux.statut, deux.motif) == (A_VERIFIER, "2 entreprises possibles au répertoire")


def test_nom_ou_code_postal_differents_ne_correspondent_pas(v):
    assert v(candidat(), resultat_api(nom="AUTRE CHOSE")).statut == A_VERIFIER
    ailleurs = resultat_api(siege={"code_postal": "92000"})
    assert v(candidat(), ailleurs).statut == A_VERIFIER


def test_enseigne_d_un_etablissement_suffit(v):
    r = resultat_api(
        nom="DUPONT JEAN",
        matching_etablissements=[{"code_postal": "75000", "liste_enseignes": ["SALON FICTIF"]}],
    )
    assert v(candidat(), r).statut == VERIFIEE


@pytest.mark.parametrize(
    ("champ", "valeur", "motif"),
    [
        ("etat_administratif", "C", "entreprise fermée"),
        ("statut_diffusion", "P", "diffusion partielle au répertoire Sirene"),
        ("opposition_diffusion_commerciale", True, "opposée à l'usage commercial de ses données"),
    ],
)
def test_exclusions_du_repertoire(v, champ, valeur, motif):
    r = v(candidat(), resultat_api(**{champ: valeur}))
    assert (r.statut, r.motif) == (EXCLUE, motif)


def test_activite_differente_du_metier(v):
    r = v(candidat(), resultat_api(activite_principale="47.11B"))
    assert r.statut == A_VERIFIER


def test_regle_4_adresse_personnelle_d_entrepreneur_individuel(v):
    ei = resultat_api(
        nom="JEAN DUPONT",
        nature_juridique="1000",
        siege={"code_postal": "75000", "liste_enseignes": ["SALON FICTIF"]},
        dirigeants=[{"type_dirigeant": "personne physique", "prenoms": "Jean", "nom": "Dupont"}],
    )
    perso = v(candidat(emails=("jean.dupont@orange.fr",)), ei)
    assert (perso.statut, perso.motif) == (EXCLUE, "adresse personnelle d'entrepreneur individuel")
    generique = v(candidat(emails=("jean.dupont@orange.fr", "contact.salon@orange.fr")), ei)
    assert generique.email_contact == "contact.salon@orange.fr"


def test_societe_peut_utiliser_une_adresse_grand_public(v):
    r = v(candidat(emails=("jean.dupont@orange.fr",)), resultat_api())
    assert r.statut == VERIFIEE


def test_email_sur_domaine_propre_signale_un_site_possible(v):
    r = v(candidat(emails=("contact@salon-fictif.invalid",)), resultat_api())
    assert r.statut == A_VERIFIER
    assert "site possible" in r.motif


def test_domaine_au_nom_de_l_entreprise_signale_un_site_possible(v):
    r = v(candidat(), resultat_api(), resoudre=lambda d: d == "salon-fictif.fr")
    assert (r.statut, r.motif) == (A_VERIFIER, "le domaine salon-fictif.fr existe : site possible")


def test_domaines_possibles():
    assert domaines.domaines_possibles("L'Atelier Été", "Saint-Denis") == [
        "latelierete.fr",
        "latelierete.com",
        "latelier-ete.fr",
        "latelier-ete.com",
        "latelierete-saintdenis.fr",
        "latelierete-saintdenis.com",
        "latelier-ete-saintdenis.fr",
        "latelier-ete-saintdenis.com",
    ]


def test_adresses_generiques_en_premier():
    gardees = adresses.adresses_utilisables(
        ["fictif.paris@gmail.com", "contact@gmail.com"], "Salon Fictif", True, ()
    )
    assert gardees == ["contact@gmail.com", "fictif.paris@gmail.com"]


def test_prenom_du_dirigeant_dans_l_enseigne_ne_suffit_pas():
    assert not adresses.porte_le_nom_de_l_enseigne(
        "jean.d@gmail.com", "Coiffure Jean", ("Jean Dupont",)
    )


def test_nom_different_retrouve_par_adresse_et_metier(config):
    appels = []
    au_nom_du_patron = resultat_api(
        nom="JEAN DUPONT",
        matching_etablissements=[
            {"code_postal": "75000", "adresse": "1 RUE IMAGINAIRE 75000 PARIS"}
        ],
    )

    def chercher(chemin, parametres):
        appels.append(parametres)
        if "activite_principale" in parametres:  # recherche par adresse
            return {"results": [au_nom_du_patron]}
        return {"results": [au_nom_du_patron]}  # le nom ne correspond pas

    c = candidat(adresse="1 Rue Imaginaire")
    r = verifier(c, config.metier("coiffeur"), chercher, AUCUN_DOMAINE)
    assert r.statut == VERIFIEE
    assert appels[1]["q"] == "1 Rue Imaginaire"


def test_adresse_voisine_ne_suffit_pas(config):
    # « 1 Rue Imaginaire » ne doit pas correspondre au « 11 RUE IMAGINAIRE ».
    voisin = resultat_api(
        nom="AUTRE",
        matching_etablissements=[
            {"code_postal": "75000", "adresse": "11 RUE IMAGINAIRE 75000 PARIS"}
        ],
    )
    c = candidat(adresse="1 Rue Imaginaire")
    r = verifier(c, config.metier("coiffeur"), api(voisin), AUCUN_DOMAINE)
    assert r.motif == "introuvable au répertoire des entreprises"
