from devanture import base
from devanture.modeles import Candidat, Fait


def candidat(nom="Salon Fictif"):
    return Candidat(
        cle="osm:node/1",
        nom=nom,
        metier="coiffeur",
        faits=[
            Fait(
                "email",
                "contact@salon-fictif.invalid",
                "OpenStreetMap",
                "https://www.openstreetmap.org/node/1",
            )
        ],
    )


def test_relancer_ne_cree_pas_de_doublon():
    conn = base.ouvrir(":memory:")
    assert base.enregistrer_candidat(conn, candidat()) is True
    assert base.enregistrer_candidat(conn, candidat()) is False
    assert conn.execute("SELECT COUNT(*) FROM entreprises").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM faits").fetchone()[0] == 1


def test_un_nouveau_sourcing_ne_fait_pas_reculer_le_statut():
    conn = base.ouvrir(":memory:")
    base.enregistrer_candidat(conn, candidat())
    conn.execute("UPDATE entreprises SET statut = 'vérifiée'")
    base.enregistrer_candidat(conn, candidat(nom="Salon Fictif Renommé"))
    ligne = conn.execute("SELECT nom, statut FROM entreprises").fetchone()
    assert (ligne["nom"], ligne["statut"]) == ("Salon Fictif Renommé", "vérifiée")


def test_les_faits_gardent_leur_source():
    conn = base.ouvrir(":memory:")
    base.enregistrer_candidat(conn, candidat())
    fait = conn.execute("SELECT source, url_source FROM faits").fetchone()
    assert fait["source"] == "OpenStreetMap"
    assert fait["url_source"].endswith("/node/1")


def test_cree_le_dossier_de_la_base(tmp_path):
    chemin = tmp_path / "data" / "test.sqlite"
    base.ouvrir(chemin).close()
    assert chemin.exists()


def test_ajoute_les_nouvelles_colonnes_a_une_ancienne_base(tmp_path):
    import sqlite3

    chemin = tmp_path / "ancienne.sqlite"
    ancienne = sqlite3.connect(chemin)
    ancienne.execute(
        "CREATE TABLE entreprises (id INTEGER PRIMARY KEY, cle TEXT NOT NULL UNIQUE, "
        "nom TEXT NOT NULL, metier TEXT NOT NULL, statut TEXT NOT NULL, "
        "cree_le TEXT NOT NULL DEFAULT (datetime('now')), "
        "maj_le TEXT NOT NULL DEFAULT (datetime('now')))"
    )
    ancienne.close()
    conn = base.ouvrir(chemin)
    colonnes = {c["name"] for c in conn.execute("PRAGMA table_info(entreprises)")}
    assert {"motif", "email_contact"} <= colonnes


def test_charger_et_enregistrer_une_verification():
    conn = base.ouvrir(":memory:")
    base.enregistrer_candidat(conn, candidat())
    (c,) = base.charger(conn, base.SOURCEE)
    assert c.valeur("email") == "contact@salon-fictif.invalid"
    c.faits = [Fait("siren", "000000001", "API", "u")]
    base.enregistrer_verification(conn, c, base.EXCLUE, "entreprise fermée")
    assert base.charger(conn, base.SOURCEE) == []
    ligne = conn.execute("SELECT statut, motif FROM entreprises").fetchone()
    assert (ligne["statut"], ligne["motif"]) == (base.EXCLUE, "entreprise fermée")
    assert conn.execute("SELECT COUNT(*) FROM faits").fetchone()[0] == 2
