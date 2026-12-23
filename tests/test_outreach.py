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


def test_regle_2_un_seul_module_peut_envoyer():
    source = Path(__file__).parent.parent / "src"
    envoyeurs = {f.name for f in source.rglob("*.py") if "smtplib" in f.read_text("utf-8")}
    assert envoyeurs == {"envoi.py", "__main__.py"}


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
    monkeypatch.setattr(cli, "commande_envoyer", lambda a: 0)
    lot = argparse.Namespace(config=args.config, metier="coiffeur", nombre=10)
    # Plafond de 5 par semaine, 3 déjà faites : 2 au plus, et une seule est vérifiée.
    assert cli.commande_lot(lot) == 0
    assert appels == [4]


class FauxSmtp:
    envoyes: list = []

    def __init__(self, hote):
        FauxSmtp.envoyes = []

    def login(self, adresse, mot_de_passe):
        pass

    def send_message(self, courriel):
        FauxSmtp.envoyes.append(courriel)
        return {}

    def quit(self):
        pass


class FauxImapReponses(FauxImap):
    repondu: set = set()

    def select(self, dossier, readonly=False):
        return "OK", [b"0"]

    def search(self, charset, *criteres):
        adresse = criteres[1].strip('"')
        return "OK", [b"7" if adresse in FauxImapReponses.repondu else b""]


def envoyer(args, jour, pauses=None):
    return cli.commande_envoyer(
        args, FauxSmtp, FauxImapReponses, jour, (pauses if pauses is not None else []).append
    )


def test_envoi_plafonne_et_espace(tmp_path, monkeypatch):
    args, conn = preparer(tmp_path, monkeypatch)
    texte_config = (
        Path(args.config).read_text(encoding="utf-8").replace("par_jour = 10", "par_jour = 1")
    )
    Path(args.config).write_text(texte_config, encoding="utf-8")
    assert envoyer(args, date(2026, 12, 21)) == 0
    assert [c["To"] for c in FauxSmtp.envoyes] == ["contact1@salon.invalid"]  # 1 par jour
    assert envoyer(args, date(2026, 12, 21)) == 0
    assert FauxSmtp.envoyes == []  # limite du jour déjà atteinte
    pauses = []
    texte_config = texte_config.replace("par_jour = 1", "par_jour = 10")
    Path(args.config).write_text(texte_config, encoding="utf-8")
    assert envoyer(args, date(2026, 12, 22), pauses) == 0
    # n° 2 envoyée ; n° 3 écartée (adresse sans source) : aucune pause nécessaire
    assert [c["To"] for c in FauxSmtp.envoyes] == ["contact2@salon.invalid"]


def test_regle_3_opposition_verifiee_avant_envoi(tmp_path, monkeypatch):
    args, conn = preparer(tmp_path, monkeypatch)
    base.enregistrer_opposition(conn, 1, "contact1@salon.invalid")
    assert envoyer(args, date(2026, 12, 21)) == 0
    assert "contact1@salon.invalid" not in [c["To"] for c in FauxSmtp.envoyes]


def test_une_seule_relance_et_arret_si_reponse(tmp_path, monkeypatch, capsys):
    args, conn = preparer(tmp_path, monkeypatch)
    FauxImapReponses.repondu = set()
    assert envoyer(args, date(2026, 12, 21)) == 0  # premiers messages des n° 1 et 2
    FauxImapReponses.repondu = {"contact2@salon.invalid"}

    assert envoyer(args, date(2026, 12, 24)) == 0  # J+3 : trop tôt pour relancer
    assert FauxSmtp.envoyes == []
    assert base.entreprise(conn, 2)["statut"] == base.A_REPONDU
    assert "n° 2 a répondu" in capsys.readouterr().out

    assert envoyer(args, date(2026, 12, 26)) == 0  # J+5 : relance de la n° 1 seulement
    assert [(c["To"], c["Subject"][:4]) for c in FauxSmtp.envoyes] == [
        ("contact1@salon.invalid", "Re :")
    ]
    assert envoyer(args, date(2026, 12, 31)) == 0  # jamais de deuxième relance
    assert FauxSmtp.envoyes == []
