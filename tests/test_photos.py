from pathlib import Path

from devanture.mockup import photos

TOML = """
auteur = "Auteur Fictif"
source = "Unsplash"
url_source = "https://unsplash.com/photos/fictive"
licence = "Licence Unsplash"
alt = "Ciseaux et peigne posés sur une tablette"
ratio = [16, 9]

[fichiers]
800 = "a-800.webp"
1600 = "a-1600.webp"
"""


def creer(racine: Path, toml: str = TOML, tailles=(1000, 2000), metier="coiffeur") -> Path:
    dossier = racine / metier
    dossier.mkdir(parents=True)
    (dossier / "photo.toml").write_text(toml, encoding="utf-8")
    for nom, taille in zip(("a-800.webp", "a-1600.webp"), tailles, strict=False):
        (dossier / nom).write_bytes(b"0" * taille)
    return racine


def test_charge_une_photo_complete(tmp_path):
    photo = photos.charger(creer(tmp_path), "coiffeur")
    assert photo is not None
    assert sorted(photo.fichiers) == [800, 1600]
    assert photo.auteur == "Auteur Fictif" and photo.licence == "Licence Unsplash"
    assert photo.ratio == (16, 9)


def test_sans_dossier_renvoie_none(tmp_path):
    assert photos.charger(tmp_path, "plombier") is None


def test_licence_ou_auteur_manquant_renvoie_none(tmp_path):
    sans_licence = TOML.replace('licence = "Licence Unsplash"\n', "")
    assert photos.charger(creer(tmp_path / "a", sans_licence), "coiffeur") is None
    sans_auteur = TOML.replace('auteur = "Auteur Fictif"\n', "")
    assert photos.charger(creer(tmp_path / "b", sans_auteur), "coiffeur") is None


def test_fichier_absent_renvoie_none(tmp_path):
    assert photos.charger(creer(tmp_path, tailles=(1000,)), "coiffeur") is None


def test_trop_lourde_renvoie_none(tmp_path):
    lourdes = (photos.POIDS_MAX_PHOTOS, 1)
    assert photos.charger(creer(tmp_path, tailles=lourdes), "coiffeur") is None


def test_copier_renvoie_srcset_et_credit(tmp_path):
    photo = photos.charger(creer(tmp_path / "assets"), "coiffeur")
    ctx = photos.copier(photo, tmp_path / "maquette")
    assert ctx["credit"] == "Photo d'illustration · Auteur Fictif / Unsplash"
    assert ctx["srcset"] == "photos/a-800.webp 800w, photos/a-1600.webp 1600w"
    assert ctx["src"] == "photos/a-1600.webp"
    assert (ctx["largeur"], ctx["hauteur"]) == (1600, 900)
    assert ctx["alt"].startswith("Ciseaux")
    assert (tmp_path / "maquette" / "photos" / "a-800.webp").exists()
