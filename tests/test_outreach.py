import argparse
from datetime import date
from pathlib import Path

from devanture import __main__ as cli
from devanture import base
from devanture.mockup.generation import Expediteur
from devanture.modeles import Candidat, Fait
from devanture.outreach import gmail, message

EXP = Expediteur("Prénom Fictif", "expediteur@exemple.invalid")
U = "https://www.openstreetmap.org/node/1"


class FauxImap:
    def __init__(self, hote):
        self.deposes: list[tuple[str, str, bytes]] = []
        FauxImap.dernier = self

    def login(self, utilisateur, mot_de_passe):
        if mot_de_passe != "bon":
            raise gmail.imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    def list(self):
        return "OK", [
            b'(\\HasNoChildren) "/" "INBOX"',
            b'(\\Drafts \\HasNoChildren) "/" "[Gmail]/Brouillons"',
        ]

    def append(self, dossier, drapeaux, date_, octets):
        self.deposes.append((dossier, drapeaux, octets))
        return "OK", []

    def logout(self):
        pass


def texte(**autres):
    valeurs = dict(
        nom="Salon Fictif",
        ville="Paris",
        url="https://x.pages.dev/abc/",
        expire_le="20 janvier 2027",
        email="contact@salon.invalid",
        source_email="OpenStreetMap",
        url_source_email=U,
        expediteur=EXP,
        offre=message.Offre("149 €", "nom de domaine compris la première année"),
    )
    valeurs.update(autres)
    return message.corps(**valeurs)


def test_regle_4_le_message_dit_qui_ecrit_d_ou_vient_l_adresse_et_comment_refuser():
    t = texte()
    assert "Prénom Fictif" in t and "expediteur@exemple.invalid" in t
    assert "contact@salon.invalid est publiée sur OpenStreetMap" in t and U in t
    assert "non merci" in t
    assert "https://x.pages.dev/abc/" in t and "149 €" in t and "20 janvier 2027" in t


def test_regle_4_texte_brut_sans_pixel_de_suivi():
    courriel = message.construire("contact@salon.invalid", "Salon Fictif", texte(), EXP)
    assert courriel.get_content_type() == "text/plain"
    assert "<img" not in courriel.as_string()
    assert courriel["Subject"] == "Une proposition de site pour Salon Fictif"


def test_regle_2_aucun_envoi_possible_dans_le_code():
    source = Path(__file__).parent.parent / "src"
    for fichier in source.rglob("*.py"):
        contenu = fichier.read_text(encoding="utf-8")
        assert "smtplib" not in contenu and ".send(" not in contenu, fichier


def test_brouillon_range_dans_le_dossier_brouillons():
    courriel = message.construire("contact@salon.invalid", "Salon Fictif", texte(), EXP)
    with gmail.Brouillons("moi@exemple.invalid", "bon", FauxImap) as b:
        b.deposer(courriel)
    dossier, drapeaux, _ = FauxImap.dernier.deposes[0]
    assert dossier == '"[Gmail]/Brouillons"' and drapeaux == "(\\Draft)"


def preparer(tmp_path, monkeypatch):
    config = (Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8")
    config = config.replace(
        'base = "data/devanture.sqlite"', f'base = "{(tmp_path / "b.sqlite").as_posix()}"'
    )
    (tmp_path / "config.toml").write_text(config, encoding="utf-8")
    monkeypatch.setenv("DEVANTURE_EXPEDITEUR_NOM", EXP.nom)
    monkeypatch.setenv("DEVANTURE_EXPEDITEUR_EMAIL", EXP.email)
    monkeypatch.setenv("DEVANTURE_GMAIL_MOT_DE_PASSE_APPLI", "bon")
    conn = base.ouvrir(tmp_path / "b.sqlite")
    for i in (1, 2, 3):
        email = f"contact{i}@salon.invalid"
        faits = [Fait("ville", "Paris", "OpenStreetMap", U)]
        if i != 3:  # la n° 3 a une adresse sans source
            faits.append(Fait("email", email, "OpenStreetMap", U))
        candidat = Candidat(f"osm:node/{i}", f"Salon {i}", "coiffeur", faits)
        base.enregistrer_candidat(conn, candidat)
        base.enregistrer_verification(conn, candidat, base.VERIFIEE, email_contact=email)
        base.enregistrer_maquette(conn, i, f"jeton{i}", "2026-12-21", "2027-01-20")
        base.noter_publication(conn, i, f"https://x.pages.dev/jeton{i}/")
    return argparse.Namespace(config=tmp_path / "config.toml", max=20), conn


def test_brouillons_respectent_oppositions_et_sources(tmp_path, monkeypatch, capsys):
    args, conn = preparer(tmp_path, monkeypatch)
    base.enregistrer_opposition(conn, 2, "contact2@salon.invalid", "test")
    assert cli.commande_brouillons(args, FauxImap, date(2026, 12, 21)) == 0
    destinataires = [o.decode() for _, _, o in FauxImap.dernier.deposes]
    assert len(destinataires) == 1 and "To: contact1@salon.invalid" in destinataires[0]
    assert "règle 4" in capsys.readouterr().out  # la n° 3 est écartée faute de source

    # Relancer ne recrée pas de brouillon.
    assert cli.commande_brouillons(args, FauxImap, date(2026, 12, 22)) == 0
    assert base.message_existe(conn, 1, "premier")


def test_regle_3_un_refus_est_definitif(tmp_path, monkeypatch):
    args, conn = preparer(tmp_path, monkeypatch)
    base.enregistrer_opposition(conn, 1, "contact1@salon.invalid")
    assert base.est_opposee(conn, 1, "")
    assert base.est_opposee(conn, 99, "CONTACT1@salon.invalid")  # même adresse, autre fiche
    assert base.entreprise(conn, 1)["statut"] == base.EXCLUE


def test_mauvais_mot_de_passe_ne_note_aucun_message(tmp_path, monkeypatch, capsys):
    args, conn = preparer(tmp_path, monkeypatch)
    monkeypatch.setenv("DEVANTURE_GMAIL_MOT_DE_PASSE_APPLI", "faux")
    assert cli.commande_brouillons(args, FauxImap, date(2026, 12, 21)) == 13
    assert not base.message_existe(conn, 1, "premier")
    assert "connexion à Gmail refusée" in capsys.readouterr().out


def test_lot_respecte_le_plafond_hebdomadaire(tmp_path, monkeypatch):
    args, conn = preparer(tmp_path, monkeypatch)  # 3 maquettes créées le 21/12
    conn.execute("UPDATE maquettes SET cree_le = ?", (date.today().isoformat(),))
    conn.execute(
        "INSERT INTO entreprises (cle, nom, metier, statut)"
        " VALUES ('osm:node/9', 'S', 'coiffeur', ?)",
        (base.VERIFIEE,),
    )
    conn.commit()
    appels = []
    monkeypatch.setattr(cli, "commande_lancer", lambda a: 0)

    def fiche(a):
        appels.append(a.id)
        base.changer_statut(conn, a.id, base.MAQUETTE_PRETE)
        return 0

    monkeypatch.setattr(cli, "commande_fiche", fiche)
    monkeypatch.setattr(cli, "commande_maquette", lambda a: 0)
    monkeypatch.setattr(cli, "commande_publier", lambda a: 0)
    monkeypatch.setattr(cli, "commande_brouillons", lambda a: 0)
    lot = argparse.Namespace(config=args.config, metier="coiffeur", nombre=10)
    # Plafond de 5 par semaine, 3 déjà faites : 2 au plus, et une seule est vérifiée.
    assert cli.commande_lot(lot) == 0
    assert appels == [4]
