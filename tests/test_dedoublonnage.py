from devanture.modeles import Candidat, Fait
from devanture.sourcing.dedoublonnage import dedoublonner, normaliser


def candidat(cle, nom, code_postal=""):
    faits = [Fait("code_postal", code_postal, "OpenStreetMap", "u")] if code_postal else []
    return Candidat(cle=cle, nom=nom, metier="coiffeur", faits=faits)


def test_normaliser():
    assert normaliser("  L'Atelier  Coiff' ÉTÉ ") == "latelier coiff ete"


def test_meme_cle_ou_meme_nom_au_meme_code_postal():
    resultat = dedoublonner(
        [
            candidat("osm:node/1", "Salon Fictif", "75000"),
            candidat("osm:node/1", "Salon Fictif", "75000"),
            candidat("osm:way/9", "SALON fictif", "75000"),
            candidat("osm:node/2", "Salon Fictif", "92000"),
            candidat("osm:node/3", "Sans Adresse"),
            candidat("osm:node/4", "Sans Adresse"),
        ]
    )
    assert [c.cle for c in resultat] == ["osm:node/1", "osm:node/2", "osm:node/3", "osm:node/4"]
