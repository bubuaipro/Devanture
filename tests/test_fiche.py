import json

import pytest

from devanture.ai import claude
from devanture.brief import controles, fiche
from devanture.modeles import Fait

FAMILLES = ("commerce-de-quartier", "artisan-chantier", "atelier-createur")


def editorial(**autres):
    e = {
        "famille": "commerce-de-quartier",
        "palette": {"fond": "#ffffff", "texte": "#1a1a1a", "accent": "#8a3b12"},
        "typographies": {"titre": "Fraunces", "texte": "Inter"},
        "titre": "Votre coiffeur de quartier",
        "sous_titre": "Coupes, couleurs et coiffage, sur rendez-vous ou sans.",
        "appel_action": "Appeler le salon",
    }
    e.update(autres)
    return e


def test_la_fiche_ne_contient_que_des_faits_sources():
    faits = [
        Fait("nom", "Salon Fictif", "OpenStreetMap", "u1"),
        Fait("email", "contact@salon.invalid", "OpenStreetMap", "u1"),
        Fait("telephone", "+33 1 00 00 00 00", "OpenStreetMap", "u1"),
        Fait("siren", "000000001", "API", "u2"),
    ]
    f = fiche.construire(1, "coiffeur", faits)
    assert set(f["faits"]) == {"nom", "telephone"}  # ni e-mail ni SIREN sur la maquette
    assert all(v["source"] and v["url_source"] for v in f["faits"].values())
    assert {"adresse", "horaires", "services", "photos"} <= set(f["a_completer"])


def test_editorial_correct():
    assert controles.erreurs_editorial(editorial(), FAMILLES) == []


@pytest.mark.parametrize(
    ("changement", "attendu"),
    [
        ({"titre": "Le meilleur salon de Paris"}, "meilleur"),
        ({"sous_titre": "Plus de 20 ans d'expérience"}, "chiffre"),
        ({"sous_titre": "Noté par nos clients satisfaits"}, "invérifiable"),
        ({"appel_action": "Salon certifié, appelez"}, "certifié"),
        ({"famille": "inconnue"}, "famille inconnue"),
        ({"palette": {"fond": "#ffffff", "texte": "#cccccc", "accent": "#8a3b12"}}, "4,5:1"),
        ({"palette": {"fond": "#fff", "texte": "#000000", "accent": "#000000"}}, "mal formées"),
        ({"titre": "x" * 61}, "trop long"),
    ],
)
def test_editorial_refuse(changement, attendu):
    erreurs = controles.erreurs_editorial(editorial(**changement), FAMILLES)
    assert any(attendu in e for e in erreurs), erreurs


def test_contraste():
    assert round(controles.contraste("#000000", "#ffffff"), 1) == 21.0


def test_refuse_de_lancer_avec_une_cle_api(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    with pytest.raises(claude.ErreurClaude, match="règle 10"):
        claude.demander_json("q", {}, executer=lambda c: "{}")


def test_lit_la_sortie_structuree(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    commandes = []

    def executer(commande):
        commandes.append(commande)
        return json.dumps({"is_error": False, "structured_output": {"a": 1}})

    assert claude.demander_json("q", {"type": "object"}, executer) == {"a": 1}
    assert "--json-schema" in commandes[0] and "--tools" in commandes[0]


def test_limite_atteinte_donne_une_erreur_claire(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    sortie = json.dumps({"is_error": True, "result": "limit reached"})
    with pytest.raises(claude.ErreurClaude, match="limit reached"):
        claude.demander_json("q", {}, lambda c: sortie)


def test_consigne_remplie():
    texte = claude.consigne(
        "consigne_fiche.md", metier="Coiffeur", nom="Salon Fictif", ville="Paris", familles="a, b"
    )
    assert "Salon Fictif" in texte and "{" not in texte.split("Réponds")[0]
