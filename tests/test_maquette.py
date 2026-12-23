from datetime import date

import pytest

from devanture.config import charger_config
from devanture.mockup import controles, formats, generation, identite, polices
from devanture.mockup.generation import Expediteur

EXPEDITEUR = Expediteur("Prénom Fictif", "expediteur@exemple.invalid")
U = "https://www.openstreetmap.org/node/1"


def fiche_demo(**faits_en_plus):
    faits = {
        "nom": "Salon Fictif",
        "adresse": "1 Rue Imaginaire",
        "code_postal": "75000",
        "ville": "Paris",
        "telephone": "+33 1 00 00 00 00",
        "horaires": "Tu-Sa 09:00-19:00; Mo off",
        **faits_en_plus,
    }
    return {
        "entreprise_id": 1,
        "metier": "coiffeur",
        "faits": {
            k: {"valeur": v, "source": "OpenStreetMap", "url_source": U} for k, v in faits.items()
        },
        "a_completer": ["services"],
        "editorial": {
            "titre": "Votre salon de coiffure à Paris",
            "sous_titre": "Appelez le salon pour convenir de votre venue.",
            "appel_action": "Appeler le salon",
        },
    }


CONFIG = charger_config()


def ident(famille="vitrine", cle="1"):
    return identite.choisir(cle, famille, CONFIG.identites[famille])


def rendre(fiche, photo=None, famille="vitrine"):
    return generation.rendre(
        fiche, "Coiffeur", ident(famille), EXPEDITEUR, "", date(2026, 12, 18), photo
    )


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("Tu-Sa 09:00-19:00; Mo off", [("Lundi", "fermé"), ("Du mardi au samedi", "9 h – 19 h")]),
        ("Mo,We 08:30-12:00,14:00-18:00", [("Lundi, mercredi", "8 h 30 – 12 h et 14 h – 18 h")]),
        ("Mo off; Tu-Sa 09:00-19:00", [("Lundi", "fermé"), ("Du mardi au samedi", "9 h – 19 h")]),
        ("24/7", None),
        ("Mo-Fr 09:00-18:00; PH off", None),
    ],
)
def test_horaires(brut, attendu):
    assert formats.horaires(brut) == attendu


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("+33 1 23 45 67 89", ("01 23 45 67 89", "tel:+33123456789")),
        ("01.23.45.67.89;+33 6 00 00 00 00", ("01 23 45 67 89", "tel:+33123456789")),
        ("123", None),
    ],
)
def test_telephone(brut, attendu):
    assert formats.telephone(brut) == attendu


def test_regle_8_bandeau_noindex_et_lien_de_suppression():
    html = rendre(fiche_demo())
    assert "Proposition non officielle réalisée par Prénom Fictif" in html
    assert "sans lien avec Salon Fictif" in html
    assert '<meta name="robots" content="noindex' in html
    assert "mailto:expediteur@exemple.invalid?subject=Suppression" in html
    assert "17 janvier 2027" in html  # suppression à 30 jours


def test_appel_et_faits_affiches():
    html = rendre(fiche_demo())
    assert 'href="tel:+33100000000"' in html
    assert "Du mardi au samedi" in html
    assert "© contributeurs OpenStreetMap" in html
    assert "issues d&#39;OpenStreetMap" in html  # apostrophe échappée par Jinja2


def test_les_donnees_osm_sont_echappees():
    html = rendre(fiche_demo(nom='<script>alert("x")</script>'))
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


@pytest.mark.parametrize("famille", ["vitrine", "plaque"])
def test_information_manquante_affichee_a_completer(famille):
    fiche = fiche_demo()
    del fiche["faits"]["telephone"]
    del fiche["faits"]["horaires"]
    html = rendre(fiche, famille=famille)
    assert "tel:" not in html
    assert "Numéro de téléphone à compléter" in html
    assert "Horaires à compléter" in html


def test_controles_acceptent_une_maquette_correcte(tmp_path):
    html = rendre(fiche_demo())
    (tmp_path / "index.html").write_text(html, encoding="utf-8")
    autorises = [
        "1 Rue Imaginaire",
        "75000",
        "01 00 00 00 00",
        "9 h – 19 h",
        "18 décembre 2026",
        "17 janvier 2027",
    ]
    assert controles.erreurs_maquette(html, tmp_path, autorises) == []


def test_controles_detectent_un_chiffre_invente_et_du_javascript(tmp_path):
    html = rendre(fiche_demo()).replace(
        "</main>", "<p>Plus de 500 clients</p><script>x()</script></main>"
    )
    erreurs = controles.erreurs_maquette(html, tmp_path, [])
    assert any("500" in e for e in erreurs)
    assert "JavaScript présent" in erreurs


def test_controles_detectent_bandeau_absent_et_poids(tmp_path):
    (tmp_path / "gros.bin").write_bytes(b"0" * (controles.POIDS_MAX + 1))
    erreurs = controles.erreurs_maquette("<html></html>", tmp_path, [])
    assert any("bandeau" in e for e in erreurs)
    assert any("noindex" in e for e in erreurs)
    assert any("trop lourde" in e for e in erreurs)


def test_polices_copiees_localement(tmp_path):
    css = (
        "/* latin-ext */\n@font-face { src: url(https://fonts.gstatic.com/a.woff2); }\n"
        "/* latin */\n@font-face { font-family: 'X'; src: url(https://fonts.gstatic.com/b.woff2); }"
    )
    appels = []

    def telecharger(url):
        appels.append(url)
        return css.encode() if "googleapis" in url else b"woff2"

    regles = polices.preparer([("X", "400")], tmp_path / "polices", tmp_path / "cache", telecharger)
    assert "gstatic" not in regles and "polices/" in regles
    assert len(list((tmp_path / "polices").iterdir())) == 1  # jeu « latin » seulement
    polices.preparer([("X", "400")], tmp_path / "polices2", tmp_path / "cache", telecharger)
    assert sum("b.woff2" in a for a in appels) == 1  # le cache évite un 2e téléchargement


def test_site_jamais_indexable(tmp_path):
    generation.preparer_site(tmp_path)
    assert "noindex" in (tmp_path / "_headers").read_text()
    assert "Disallow: /" in (tmp_path / "robots.txt").read_text()


def test_jeton_aleatoire():
    jetons = {generation.nouveau_jeton() for _ in range(100)}
    assert len(jetons) == 100 and all(len(j) == 16 for j in jetons)


PHOTO = {
    "src": "photos/a-1600.webp",
    "srcset": "photos/a-800.webp 800w, photos/a-1600.webp 1600w",
    "alt": "Ciseaux et peigne posés sur une tablette",
    "credit": "Photo d'illustration · Auteur Fictif / Unsplash",
    "url_source": "https://unsplash.com/photos/fictive",
    "largeur": 1600,
    "hauteur": 900,
}


def test_bande_photo_avec_legende():
    html = rendre(fiche_demo(), PHOTO)
    assert 'srcset="photos/a-800.webp 800w, photos/a-1600.webp 1600w"' in html
    assert 'width="1600" height="900"' in html
    assert 'loading="lazy"' in html
    assert "Photo d&#39;illustration · Auteur Fictif / Unsplash" in html


def test_sans_photo_pas_de_cadre_vide():
    html = rendre(fiche_demo())
    assert "<img" not in html
    assert 'class="cadre"' not in html


def test_tarifs_a_completer_sans_prix_invente():
    html = rendre(fiche_demo())
    assert html.count("Prestation à compléter") == 4
    assert "Cette liste se remplit avec vous" in html


@pytest.mark.parametrize("famille", ["vitrine", "plaque"])
def test_chaque_famille_a_son_gabarit_et_ses_controles(famille, tmp_path):
    html = rendre(fiche_demo(), famille=famille)
    assert {"vitrine": 'class="devanture"', "plaque": 'class="plaque"'}[famille] in html
    autorises = [
        "1 Rue Imaginaire",
        "75000",
        "01 00 00 00 00",
        "9 h – 19 h",
        "18 décembre 2026",
        "17 janvier 2027",
    ]
    assert controles.erreurs_maquette(html, tmp_path, autorises) == []


def test_identite_stable_et_variee():
    assert ident(cle="42") == ident(cle="42")
    tirages = {
        (ident(cle=str(i)).palette["nom"], ident(cle=str(i)).police_titre) for i in range(60)
    }
    assert len(tirages) >= 8  # les entreprises ne se ressemblent pas toutes


# Paires texte/fond réellement utilisées par chaque gabarit (contraste AA, 4,5:1).
PAIRES = {
    "vitrine": [
        ("dorure", "boiserie"),
        ("dorure", "vitre"),
        ("blanc", "vitre"),
        ("encre", "dorure"),
        ("encre", "papier"),
    ],
    "plaque": [("blanc", "email"), ("email", "papier"), ("encre", "papier")],
}


@pytest.mark.parametrize("famille", ["vitrine", "plaque"])
def test_palettes_contraste_aa(famille):
    from devanture.brief.controles import contraste

    for palette in CONFIG.identites[famille].palettes:
        couleurs = {"blanc": "#ffffff", **palette}
        for texte, fond in PAIRES[famille]:
            ratio = contraste(couleurs[texte], couleurs[fond])
            assert ratio >= 4.5, (palette["nom"], texte, fond, round(ratio, 2))


def test_controle_refuse_une_image_sans_legende(tmp_path):
    html = rendre(fiche_demo()).replace("</main>", '<img src="x.webp" alt=""></main>')
    erreurs = controles.erreurs_maquette(html, tmp_path, ["1 Rue Imaginaire", "75000"])
    assert "légende de la photo absente" in erreurs


def test_le_tiret_de_l_enseigne_ne_commence_jamais_une_ligne():
    assert generation.enseigne("Salon Fictif - Coiffure") == "Salon Fictif\u00a0- Coiffure"
    assert generation.enseigne("Saint-Maur Coiffure") == "Saint-Maur Coiffure"


def test_carte_openstreetmap_centree_sur_l_entreprise():
    html = rendre(fiche_demo(latitude="48.8123", longitude="2.2345"))
    assert '<iframe class="carte" src="https://www.openstreetmap.org/export/embed.html' in html
    assert "marker=48.812300,2.234500" in html
    assert 'loading="lazy"' in html and 'title="Carte OpenStreetMap : Salon Fictif"' in html


def test_sans_coordonnees_pas_de_carte():
    assert "<iframe" not in rendre(fiche_demo())
    assert generation.carte("", "2.3") is None
    assert generation.carte("123", "2.3") is None


def test_adresse_absente_a_completer():
    fiche = fiche_demo()
    for champ in ("adresse", "code_postal", "ville"):
        del fiche["faits"][champ]
    assert "Adresse à compléter." in rendre(fiche)
