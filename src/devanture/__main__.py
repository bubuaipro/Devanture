"""Ligne de commande : `python -m devanture sourcer --metier coiffeur`.

Les sorties n'affichent que des compteurs : aucun nom ni e-mail de prospect dans les
logs (règle 9).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

from devanture import base
from devanture.ai import claude
from devanture.brief import controles, fiche
from devanture.config import CONFIG_PAR_DEFAUT, charger_config
from devanture.mockup import controles as controles_maquette
from devanture.mockup import generation, identite, photos, polices, publication
from devanture.mockup.generation import Expediteur
from devanture.outreach import envoi, gmail, message
from devanture.sourcing import osm
from devanture.sourcing.dedoublonnage import dedoublonner
from devanture.verify import domaines
from devanture.verify.verification import verifier


def commande_sourcer(args: argparse.Namespace) -> int:
    config = charger_config(args.config)
    candidats = dedoublonner(osm.sourcer(config, args.metier))
    conn = base.ouvrir(config.chemin_base)
    nouveaux = sum(base.enregistrer_candidat(conn, c) for c in candidats)
    conn.close()
    print(
        f"{len(candidats)} candidats « {args.metier} » trouvés dans OpenStreetMap, "
        f"dont {nouveaux} nouveaux, enregistrés dans {config.chemin_base}."
    )
    return 0


def commande_verifier(args: argparse.Namespace, attendre=time.sleep) -> int:
    config = charger_config(args.config)
    if not domaines.dns_disponible():
        print("Le DNS ne répond pas : impossible de chercher les domaines. Rien n'a été vérifié.")
        return 5
    conn = base.ouvrir(config.chemin_base)
    statuts = [base.SOURCEE, base.A_VERIFIER] if args.revoir else [base.SOURCEE]
    candidats = [c for s in statuts for c in base.charger(conn, s, args.metier)]
    bilan: Counter[str] = Counter()
    motifs: Counter[str] = Counter()
    derniere_erreur = ""
    for i, candidat in enumerate(candidats):
        if i:  # au plus N requêtes par seconde (config.toml)
            attendre(1 / config.requetes_par_seconde)
        try:
            resultat = verifier(candidat, config.metier(candidat.metier))
        except requests.RequestException as exc:
            # Panne réseau passagère : l'entreprise garde son statut, on la refera.
            bilan["erreur réseau, à relancer"] += 1
            derniere_erreur = type(exc).__name__
            continue
        candidat.faits = resultat.faits
        base.enregistrer_verification(
            conn, candidat, resultat.statut, resultat.motif, resultat.email_contact
        )
        bilan[resultat.statut] += 1
        if resultat.motif:
            # Motif sans le nom de domaine, pour n'afficher aucune donnée de prospect.
            motifs[_motif_anonyme(resultat.motif)] += 1
    conn.close()
    print(
        f"{len(candidats)} entreprises examinées : "
        + (", ".join(f"{n} {s}" for s, n in bilan.most_common()) or "aucune")
    )
    for motif, n in motifs.most_common():
        print(f"  {n} × {motif}")
    if derniere_erreur:
        print(f"Dernière erreur réseau : {derniere_erreur}. Relance la commande plus tard.")
    return 0


def _motif_anonyme(motif: str) -> str:
    """« le domaine x.fr existe : site possible » -> « site possible » (aucun nom affiché)."""
    return motif.split(" : ")[-1]


def commande_bilan(args: argparse.Namespace) -> int:
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    lignes = conn.execute(
        "SELECT metier, statut, motif FROM entreprises ORDER BY metier, statut"
    ).fetchall()
    conn.close()
    par_statut = Counter((m, s) for m, s, _ in lignes)
    par_motif = Counter((m, s, _motif_anonyme(motif)) for m, s, motif in lignes if motif)
    for (metier, statut), n in sorted(par_statut.items()):
        print(f"{metier} : {n} {statut}")
        for (m, s, motif), k in par_motif.most_common():
            if (m, s) == (metier, statut):
                print(f"  {k} × {motif}")
    return 0


def commande_publier(args: argparse.Namespace, executer=None, aujourd_hui=None) -> int:
    """Supprime les maquettes expirées puis publie les autres sur Cloudflare Pages."""
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    jour = (aujourd_hui or date.today()).isoformat()

    a_supprimer = base.maquettes_a_supprimer(conn, jour)
    valables = base.maquettes_valables(conn, jour)
    try:
        publication.assembler(
            config.chemin_site, config.chemin_publication, [m["jeton"] for m in valables]
        )
        adresse = publication.deployer(
            config.chemin_publication,
            config.projet_pages,
            executer or publication.executer_wrangler,
        )
    except publication.ErreurPublication as exc:
        # Rien n'est noté comme publié ni supprimé : relancer `publier` suffit.
        print(f"Publication interrompue : {exc}")
        return 11

    for m in a_supprimer:  # hors ligne maintenant : on efface aussi la copie locale
        shutil.rmtree(config.chemin_site / m["jeton"], ignore_errors=True)
        base.noter_suppression(conn, m["entreprise_id"], jour)
    for m in valables:
        url = f"https://{adresse}/{m['jeton']}/"
        base.noter_publication(conn, m["entreprise_id"], url)
        print(f"Entreprise n° {m['entreprise_id']} : {url}")
    print(f"{len(valables)} maquette(s) en ligne, {len(a_supprimer)} supprimée(s).")
    return 0


def commande_retirer(args: argparse.Namespace, executer=None, aujourd_hui=None) -> int:
    """Demande de suppression : retire la maquette tout de suite, puis republie."""
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    jour = (aujourd_hui or date.today()).isoformat()
    if not base.retirer_maquette(conn, args.id, jour):
        print(f"Entreprise n° {args.id} : aucune maquette en ligne.")
        return 6
    return commande_publier(args, executer, aujourd_hui)


def _source_email(conn, entreprise_id: int, email: str) -> tuple[str, str] | None:
    """Source publiée de l'adresse (règle 4) : sans elle, pas de message."""
    for fait in base.faits_de(conn, entreprise_id):
        if fait.champ == "email" and fait.valeur.strip().lower() == email.strip().lower():
            return fait.source, fait.url_source
    return None


def commande_brouillons(args: argparse.Namespace, ouvrir=None, aujourd_hui=None) -> int:
    """Un brouillon Gmail par maquette en ligne. Rien n'est envoyé (règle 2)."""
    config = charger_config(args.config)
    expediteur = _expediteur()
    mot_de_passe = os.environ.get("DEVANTURE_GMAIL_MOT_DE_PASSE_APPLI", "").replace(" ", "")
    if expediteur is None or not mot_de_passe:
        print(
            "Renseigne DEVANTURE_EXPEDITEUR_NOM, DEVANTURE_EXPEDITEUR_EMAIL et "
            "DEVANTURE_GMAIL_MOT_DE_PASSE_APPLI dans .env (voir .env.example)."
        )
        return 12
    conn = base.ouvrir(config.chemin_base)
    jour = aujourd_hui or date.today()
    offre = message.Offre(config.offre_prix, config.offre_detail)
    a_preparer = []
    for ligne in base.sans_premier_message(conn)[: args.max]:
        courriel = _courriel(conn, ligne, expediteur, offre, "premier")
        if courriel is not None:
            a_preparer.append((ligne["id"], ligne["email_contact"], courriel))

    if not a_preparer:
        print("Aucun brouillon à préparer.")
        return 0
    try:
        with gmail.Brouillons(
            expediteur.email, mot_de_passe, ouvrir or gmail.imaplib.IMAP4_SSL
        ) as b:
            for entreprise_id, email, courriel in a_preparer:
                b.deposer(courriel)
                base.noter_message(conn, entreprise_id, "premier", email, jour.isoformat())
                print(f"Entreprise n° {entreprise_id} : brouillon prêt dans Gmail.")
    except gmail.ErreurGmail as exc:
        print(f"Brouillons interrompus : {exc}")
        return 13
    print(f"{len(a_preparer)} brouillon(s) à relire puis envoyer depuis Gmail.")
    return 0


def _courriel(conn, ligne, expediteur, offre, modele: str):
    """Message prêt à partir, ou None si l'entreprise ne doit pas être contactée."""
    email = ligne["email_contact"]
    if not email or base.est_opposee(conn, ligne["id"], email):  # règle 3
        print(f"Entreprise n° {ligne['id']} : opposition ou adresse absente, ignorée.")
        return None
    source = _source_email(conn, ligne["id"], email)
    if source is None:
        print(f"Entreprise n° {ligne['id']} : adresse sans source, ignorée (règle 4).")
        return None
    faits = {f.champ: f.valeur for f in reversed(base.faits_de(conn, ligne["id"]))}
    texte = message.corps(
        nom=ligne["nom"],
        ville=faits.get("ville", ""),
        url=ligne["url"],
        expire_le=generation.date_fr(date.fromisoformat(ligne["expire_le"])),
        email=email,
        source_email=source[0],
        url_source_email=source[1],
        expediteur=expediteur,
        offre=offre,
        modele=modele,
    )
    return message.construire(email, ligne["nom"], texte, expediteur, modele == "relance")


def commande_envoyer(
    args: argparse.Namespace,
    ouvrir_smtp=None,
    ouvrir_imap=None,
    aujourd_hui=None,
    attendre=time.sleep,
) -> int:
    """Repère les réponses, envoie les relances dues puis les premiers messages (règle 2)."""
    config = charger_config(args.config)
    expediteur = _expediteur()
    mot_de_passe = os.environ.get("DEVANTURE_GMAIL_MOT_DE_PASSE_APPLI", "").replace(" ", "")
    if expediteur is None or not mot_de_passe:
        print(
            "Renseigne DEVANTURE_EXPEDITEUR_NOM, DEVANTURE_EXPEDITEUR_EMAIL (le Gmail dédié) et "
            "DEVANTURE_GMAIL_MOT_DE_PASSE_APPLI dans .env (voir .env.example)."
        )
        return 12
    conn = base.ouvrir(config.chemin_base)
    jour = aujourd_hui or date.today()
    offre = message.Offre(config.offre_prix, config.offre_detail)
    restant = config.envois_par_jour - base.envois_du_jour(conn, jour.isoformat())
    envoyes = 0
    try:
        with envoi.Boite(
            expediteur.email,
            mot_de_passe,
            ouvrir_smtp or envoi.smtplib.SMTP_SSL,
            ouvrir_imap or envoi.imaplib.IMAP4_SSL,
        ) as boite:
            # 1. Qui a répondu ? L'automate s'arrête pour elles : Bastien prend la main.
            for ligne in base.en_attente_de_reponse(conn):
                depuis = date.fromisoformat(ligne["envoye_le"])
                if boite.a_repondu(ligne["email_contact"], depuis):
                    base.changer_statut(conn, ligne["id"], base.A_REPONDU)
                    print(f"Entreprise n° {ligne['id']} a répondu : à toi de jouer dans Gmail.")

            # 2. Une relance au plus, puis 3. les premiers messages, dans la limite du jour.
            avant = (jour - timedelta(days=config.relance_apres_jours)).isoformat()
            file = [("relance", ligne) for ligne in base.a_relancer(conn, avant, jour.isoformat())]
            file += [("premier", ligne) for ligne in base.sans_premier_message(conn)]
            for type_, ligne in file:
                if envoyes >= restant:
                    print(f"Limite du jour atteinte ({config.envois_par_jour} envois).")
                    break
                courriel = _courriel(conn, ligne, expediteur, offre, type_)
                if courriel is None:
                    continue
                if envoyes:
                    attendre(config.pause_entre_envois)  # pas de rafale
                boite.envoyer(courriel)
                base.noter_message(
                    conn,
                    ligne["id"],
                    type_,
                    ligne["email_contact"],
                    jour.isoformat(),
                    jour.isoformat(),
                )
                envoyes += 1
                print(f"Entreprise n° {ligne['id']} : {type_} message envoyé.")
    except envoi.ErreurEnvoi as exc:
        print(f"Envoi interrompu : {exc}")
        return 13
    total = base.envois_du_jour(conn, jour.isoformat())
    print(f"{envoyes} message(s) envoyé(s) par ce lancement, {total} aujourd'hui en tout.")
    return 0


def commande_opposer(args: argparse.Namespace, executer=None, aujourd_hui=None) -> int:
    """Refus d'une entreprise : définitif, et sa maquette est retirée (règles 3 et 8)."""
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    ligne = base.entreprise(conn, args.id)
    if ligne is None:
        print(f"Entreprise n° {args.id} inconnue.")
        return 6
    base.enregistrer_opposition(conn, args.id, ligne["email_contact"], args.note)
    print(f"Entreprise n° {args.id} : opposition enregistrée, plus aucun message.")
    jour = (aujourd_hui or date.today()).isoformat()
    if base.retirer_maquette(conn, args.id, jour):
        return commande_publier(args, executer, aujourd_hui)
    return 0


def commande_lot(args: argparse.Namespace) -> int:
    """Sourcing, vérification, fiches, maquettes, mise en ligne et brouillons d'un métier."""
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    depuis = (date.today() - timedelta(days=7)).isoformat()
    restant = config.dossiers_par_semaine - base.maquettes_creees_depuis(conn, depuis)
    nombre = min(args.nombre, restant)
    if nombre <= 0:
        print(
            f"Plafond atteint : {config.dossiers_par_semaine} maquettes par semaine (config.toml)."
        )
    commande_lancer(argparse.Namespace(config=args.config, metier=args.metier))

    # Sans --metier : on prend les entreprises vérifiées de tous les métiers, dans l'ordre.
    filtre, parametres = "statut = ?", [base.VERIFIEE]
    if args.metier:
        filtre += " AND metier = ?"
        parametres.append(args.metier)
    faites = 0
    while faites < nombre:
        suivante = conn.execute(
            f"SELECT id FROM entreprises WHERE {filtre} ORDER BY id LIMIT 1", parametres
        ).fetchone()
        if suivante is None:
            print("Plus d'entreprise vérifiée.")
            break
        code = commande_fiche(argparse.Namespace(config=args.config, id=suivante["id"]))
        if code == 8:  # limite Claude Pro : on garde l'état et on s'arrête (règle 10)
            break
        if code != 0:
            base.changer_statut(conn, suivante["id"], base.A_VERIFIER)
            continue
        if commande_maquette(argparse.Namespace(config=args.config, id=suivante["id"])) == 0:
            faites += 1
        else:
            base.changer_statut(conn, suivante["id"], base.A_VERIFIER)

    print(f"== {faites} nouvelle(s) maquette(s). Mise en ligne :")
    if commande_publier(argparse.Namespace(config=args.config)) != 0:
        return 11
    print("== Envoi :")
    return commande_envoyer(argparse.Namespace(config=args.config))


def commande_lancer(args: argparse.Namespace) -> int:
    """Enchaîne sourcer, verifier --revoir et bilan pour les métiers demandés."""
    config = charger_config(args.config)
    metiers = [args.metier] if args.metier else sorted(config.metiers)
    for metier in metiers:
        print(f"== Sourcing : {metier}")
        try:
            commande_sourcer(argparse.Namespace(config=args.config, metier=metier))
        except Exception as exc:  # Overpass souvent saturé : on vérifie quand même
            print(f"Sourcing impossible ({type(exc).__name__}) : on garde la base actuelle.")
    print("== Vérification")
    code = commande_verifier(
        argparse.Namespace(config=args.config, metier=args.metier, revoir=True)
    )
    if code:
        return code
    print("== Bilan")
    return commande_bilan(argparse.Namespace(config=args.config))


def commande_fiche(args: argparse.Namespace, executer=None) -> int:
    """Fiche de l'entreprise demandée, ou de la première « vérifiée »."""
    config = charger_config(args.config)
    conn = base.ouvrir(config.chemin_base)
    ligne = (
        base.entreprise(conn, args.id) if args.id else base.premiere_au_statut(conn, base.VERIFIEE)
    )
    if ligne is None:
        print("Aucune entreprise à traiter.")
        return 0
    # Une fiche déjà prête ou maquettée peut être refaite (nouveaux textes).
    if ligne["statut"] not in (
        base.VERIFIEE,
        base.FICHE_PRETE,
        base.MAQUETTE_PRETE,
        base.EN_LIGNE,
    ):
        print(f"Entreprise n° {ligne['id']} au statut « {ligne['statut']} » : pas de fiche.")
        return 6

    faits = base.faits_de(conn, ligne["id"])
    nouvelle = fiche.construire(ligne["id"], ligne["metier"], faits)
    prompt = claude.consigne(
        "consigne_fiche.md",
        metier=config.metier(ligne["metier"]).libelle,
        nom=nouvelle["faits"]["nom"]["valeur"],
        ville=nouvelle["faits"].get("ville", {}).get("valeur", "à compléter"),
    )
    for essai in (1, 2):  # un second essai si l'IA ne respecte pas les contrôles
        try:
            editorial = claude.demander_json(prompt, claude.SCHEMA_EDITORIAL, executer)
        except claude.ErreurClaude as exc:
            # Limite Pro atteinte ou Claude Code absent : on s'arrête, la base est intacte.
            print(f"Fiche non créée : {exc}")
            return 8
        erreurs = controles.erreurs_editorial(editorial)
        if not erreurs:
            break
        print(f"Essai {essai} refusé : {'; '.join(erreurs)}")
        prompt += "\n\nTa réponse précédente a été refusée : " + "; ".join(erreurs)
    else:
        print("Fiche refusée deux fois : rien n'a été enregistré.")
        return 7

    nouvelle["editorial"] = editorial
    chemin = fiche.ecrire(nouvelle, config.chemin_dossiers)
    base.changer_statut(conn, ligne["id"], base.FICHE_PRETE)
    conn.close()
    print(
        f"Fiche de l'entreprise n° {ligne['id']} écrite dans {chemin} : "
        f"{len(nouvelle['faits'])} faits sourcés, {len(nouvelle['a_completer'])} à compléter."
    )
    return 0


def _expediteur() -> Expediteur | None:
    """Nom et e-mail d'expéditeur, lus dans `.env` (jamais dans Git)."""
    load_dotenv()
    nom = os.environ.get("DEVANTURE_EXPEDITEUR_NOM", "").strip()
    email = os.environ.get("DEVANTURE_EXPEDITEUR_EMAIL", "").strip()
    return Expediteur(nom, email) if nom and email else None


def commande_maquette(args: argparse.Namespace, aujourd_hui: date | None = None) -> int:
    """Maquette de l'entreprise demandée, ou de la première « fiche prête »."""
    config = charger_config(args.config)
    expediteur = _expediteur()
    if expediteur is None:
        print(
            "Renseigne DEVANTURE_EXPEDITEUR_NOM et DEVANTURE_EXPEDITEUR_EMAIL dans .env : "
            "le bandeau de la maquette doit dire qui la propose (règle 8)."
        )
        return 9
    conn = base.ouvrir(config.chemin_base)
    ligne = (
        base.entreprise(conn, args.id)
        if args.id
        else base.premiere_au_statut(conn, base.FICHE_PRETE)
    )
    if ligne is None:
        print("Aucune entreprise à traiter.")
        return 0
    chemin = fiche.chemin_fiche(config.chemin_dossiers, ligne["id"])
    pretes = (base.FICHE_PRETE, base.MAQUETTE_PRETE, base.EN_LIGNE)
    if ligne["statut"] not in pretes or not chemin.exists():
        print(f"Entreprise n° {ligne['id']} sans fiche prête : pas de maquette.")
        return 6
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    # Une fiche faite avant l'ajout de la carte n'a pas les coordonnées : on les reprend
    # en base, sans relancer l'IA.
    for champ, fait in fiche.faits_affichables(base.faits_de(conn, ligne["id"])).items():
        if champ in ("latitude", "longitude"):
            donnees["faits"].setdefault(champ, fait)

    aujourd_hui = aujourd_hui or date.today()
    jeton = base.jeton_maquette(conn, ligne["id"]) or generation.nouveau_jeton()
    dossier = config.chemin_site / jeton
    if dossier.exists():
        shutil.rmtree(dossier)
    dossier.mkdir(parents=True)
    metier = config.metier(ligne["metier"])
    ident = identite.choisir(ligne["cle"], metier.famille, config.identites[metier.famille])
    polices_css = polices.preparer(ident.polices, dossier / "polices", config.chemin_polices)
    photo = photos.charger(config.chemin_photos, ligne["metier"])
    ctx_photo = photos.copier(photo, dossier) if photo else None
    html = generation.rendre(
        donnees,
        metier.libelle,
        ident,
        expediteur,
        polices_css,
        aujourd_hui,
        ctx_photo,
        metier.lieu,
    )
    (dossier / "index.html").write_text(html, encoding="utf-8")
    generation.preparer_site(config.chemin_site)

    ctx = generation.contexte(donnees, metier.libelle, ident, expediteur, aujourd_hui)
    autorises = [f["valeur"] for f in donnees["faits"].values()]
    autorises += [ctx["cree_le"], ctx["expire_le"]]
    if ctx["telephone"]:
        autorises.append(ctx["telephone"]["affichage"])
    if ctx_photo:
        autorises.append(ctx_photo["credit"])
    for _jours, heures in ctx["horaires"] or []:
        autorises.append(heures)
    erreurs = controles_maquette.erreurs_maquette(html, dossier, autorises)
    if erreurs:
        print("Maquette refusée : " + "; ".join(erreurs))
        return 10

    base.enregistrer_maquette(
        conn,
        ligne["id"],
        jeton,
        aujourd_hui.isoformat(),
        (aujourd_hui + generation.DUREE_DE_VIE).isoformat(),
    )
    base.changer_statut(conn, ligne["id"], base.MAQUETTE_PRETE)
    conn.close()
    print(
        f"Maquette de l'entreprise n° {ligne['id']} écrite dans {dossier / 'index.html'} "
        f"({controles_maquette.poids(dossier) // 1024} Ko, {ident.famille}, "
        f"{ident.palette['nom']}, {ident.police_titre[0]}). Contrôles passés."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="devanture")
    parser.add_argument("--config", type=Path, default=CONFIG_PAR_DEFAUT)
    sous = parser.add_subparsers(dest="commande", required=True)

    p_sourcer = sous.add_parser("sourcer", help="Chercher des entreprises dans OpenStreetMap")
    p_sourcer.add_argument("--metier", required=True, help="Clé d'un métier de config.toml")
    p_sourcer.set_defaults(fonction=commande_sourcer)

    p_verifier = sous.add_parser("verifier", help="Vérifier les entreprises sourcées")
    p_verifier.add_argument("--metier", help="Limiter à un métier de config.toml")
    p_verifier.add_argument(
        "--revoir", action="store_true", help="Revérifier aussi les entreprises « à vérifier »"
    )
    p_verifier.set_defaults(fonction=commande_verifier)

    p_bilan = sous.add_parser("bilan", help="Compter les entreprises par statut et motif")
    p_bilan.set_defaults(fonction=commande_bilan)

    p_lancer = sous.add_parser("lancer", help="Tout enchaîner : sourcer, vérifier, bilan")
    p_lancer.add_argument("--metier", help="Un seul métier (par défaut : tous)")
    p_lancer.set_defaults(fonction=commande_lancer)

    p_fiche = sous.add_parser("fiche", help="Préparer la fiche d'une entreprise vérifiée")
    p_fiche.add_argument("--id", type=int, help="Numéro de l'entreprise (par défaut : la suivante)")
    p_fiche.set_defaults(fonction=commande_fiche)

    p_maquette = sous.add_parser("maquette", help="Générer la maquette d'une fiche prête")
    p_maquette.add_argument("--id", type=int, help="Numéro de l'entreprise")
    p_maquette.set_defaults(fonction=commande_maquette)

    p_publier = sous.add_parser(
        "publier", help="Mettre en ligne les maquettes et supprimer celles expirées"
    )
    p_publier.set_defaults(fonction=commande_publier)

    p_retirer = sous.add_parser("retirer", help="Retirer une maquette sur demande")
    p_retirer.add_argument("--id", type=int, required=True, help="Numéro de l'entreprise")
    p_retirer.set_defaults(fonction=commande_retirer)

    p_brouillons = sous.add_parser(
        "brouillons", help="Préparer dans Gmail le message de chaque maquette en ligne"
    )
    p_brouillons.add_argument("--max", type=int, default=20, help="Nombre maximum (20)")
    p_brouillons.set_defaults(fonction=commande_brouillons)

    p_envoyer = sous.add_parser(
        "envoyer", help="Envoyer premiers messages et relances depuis le Gmail dédié"
    )
    p_envoyer.set_defaults(fonction=commande_envoyer)

    p_opposer = sous.add_parser("opposer", help="Enregistrer le refus d'une entreprise")
    p_opposer.add_argument("--id", type=int, required=True, help="Numéro de l'entreprise")
    p_opposer.add_argument("--note", default="", help="Comment le refus est arrivé")
    p_opposer.set_defaults(fonction=commande_opposer)

    p_lot = sous.add_parser("lot", help="Tout enchaîner, du sourcing aux brouillons")
    p_lot.add_argument("--metier", help="Un seul métier, ex. coiffeur (par défaut : tous)")
    p_lot.add_argument("--nombre", type=int, default=5, help="Maquettes à créer (5)")
    p_lot.set_defaults(fonction=commande_lot)

    args = parser.parse_args(argv)
    return args.fonction(args)


if __name__ == "__main__":
    raise SystemExit(main())
