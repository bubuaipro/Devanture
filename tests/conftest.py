"""Données de test entièrement fictives : aucun vrai prospect ni vrai e-mail (règle 9).

Les adresses utilisent le domaine réservé `.invalid`, qui ne peut appartenir à personne.
"""

from pathlib import Path

import pytest

from devanture.config import charger_config

RACINE = Path(__file__).resolve().parent.parent


@pytest.fixture
def config():
    return charger_config(RACINE / "config.toml")


@pytest.fixture
def reponse_overpass():
    return {
        "elements": [
            {
                "type": "node",
                "id": 1,
                "tags": {
                    "shop": "hairdresser",
                    "name": "Salon Fictif",
                    "email": "contact@salon-fictif.invalid",
                    "phone": "+33 1 00 00 00 00",
                    "addr:housenumber": "1",
                    "addr:street": "Rue Imaginaire",
                    "addr:postcode": "75000",
                    "addr:city": "Paris",
                },
            },
            {
                "type": "way",
                "id": 2,
                "center": {"lat": 48.8, "lon": 2.3},
                "tags": {
                    "shop": "hairdresser",
                    "name": "Coupe Inventée",
                    "contact:email": "bonjour@coupe.invalid;noreply@coupe.invalid",
                },
            },
            # Ignorés : sans nom, sans e-mail utilisable, avec un site.
            {"type": "node", "id": 3, "tags": {"email": "a@sans-nom.invalid"}},
            {"type": "node", "id": 4, "tags": {"name": "Parasite", "email": "x@sentry.io"}},
            {
                "type": "node",
                "id": 5,
                "tags": {
                    "name": "A Un Site",
                    "email": "a@site.invalid",
                    "website": "https://site.invalid",
                },
            },
        ]
    }
