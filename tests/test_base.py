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
