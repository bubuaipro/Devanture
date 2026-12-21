"""Base SQLite : une ligne par entreprise, avec son statut, et ses faits sourcés.

Chaque étape lit et écrit un statut. Tout est idempotent : relancer une étape ne crée
pas de doublon, grâce aux contraintes UNIQUE et à `INSERT ... ON CONFLICT`.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from devanture.modeles import Candidat, Fait

# Statuts successifs d'une entreprise. Les étapes suivantes en ajouteront.
SOURCEE = "sourcée"
VERIFIEE = "vérifiée"  # contactable : prête pour la fiche
A_VERIFIER = "à vérifier"  # doute : Bastien tranche à la main
EXCLUE = "exclue"  # définitif, avec un motif
FICHE_PRETE = "fiche prête"  # fiche validée, prête pour la maquette
MAQUETTE_PRETE = "maquette prête"  # maquette générée et contrôlée, à relire
EN_LIGNE = "maquette en ligne"  # publiée sur Cloudflare Pages, lien prêt pour le message
MAQUETTE_SUPPRIMEE = "maquette supprimée"  # expirée ou retirée sur demande (règle 8)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS entreprises (
    id INTEGER PRIMARY KEY,
    cle TEXT NOT NULL UNIQUE,
    nom TEXT NOT NULL,
    metier TEXT NOT NULL,
    statut TEXT NOT NULL,
    motif TEXT NOT NULL DEFAULT '',
    email_contact TEXT NOT NULL DEFAULT '',
    cree_le TEXT NOT NULL DEFAULT (datetime('now')),
    maj_le TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS faits (
    id INTEGER PRIMARY KEY,
    entreprise_id INTEGER NOT NULL REFERENCES entreprises(id),
    champ TEXT NOT NULL,
    valeur TEXT NOT NULL,
    source TEXT NOT NULL,
    url_source TEXT NOT NULL,
    releve_le TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (entreprise_id, champ, valeur, source)
);

-- Une maquette par entreprise : son adresse aléatoire et sa date de suppression.
CREATE TABLE IF NOT EXISTS maquettes (
    entreprise_id INTEGER PRIMARY KEY REFERENCES entreprises(id),
    jeton TEXT NOT NULL UNIQUE,
    cree_le TEXT NOT NULL,
    expire_le TEXT NOT NULL
);
"""


# Colonnes ajoutées après la première version : ajoutées aux bases existantes.
_COLONNES_AJOUTEES = {
    "entreprises": {
        "motif": "TEXT NOT NULL DEFAULT ''",
        "email_contact": "TEXT NOT NULL DEFAULT ''",
    },
    "maquettes": {
        "url": "TEXT NOT NULL DEFAULT ''",
        "supprimee_le": "TEXT NOT NULL DEFAULT ''",
    },
}


def ouvrir(chemin: Path | str) -> sqlite3.Connection:
    """Ouvre la base (la crée au besoin), applique le schéma et le met à jour."""
    if str(chemin) != ":memory:":
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(chemin)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(_SCHEMA)
    for table, colonnes in _COLONNES_AJOUTEES.items():
        existantes = {ligne["name"] for ligne in conn.execute(f"PRAGMA table_info({table})")}
        for colonne, definition in colonnes.items():
            if colonne not in existantes:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {colonne} {definition}")
    conn.commit()
    return conn


def enregistrer_candidat(conn: sqlite3.Connection, candidat: Candidat) -> bool:
    """Ajoute ou met à jour une entreprise et ses faits. Renvoie True si elle est nouvelle.

    Une entreprise déjà connue garde son statut : une étape plus avancée n'est jamais
    ramenée en arrière par un nouveau sourcing.
    """
    deja_la = conn.execute("SELECT id FROM entreprises WHERE cle = ?", (candidat.cle,)).fetchone()
    conn.execute(
        """
        INSERT INTO entreprises (cle, nom, metier, statut) VALUES (?, ?, ?, ?)
        ON CONFLICT (cle) DO UPDATE SET nom = excluded.nom, maj_le = datetime('now')
        """,
        (candidat.cle, candidat.nom, candidat.metier, SOURCEE),
    )
    (entreprise_id,) = conn.execute(
        "SELECT id FROM entreprises WHERE cle = ?", (candidat.cle,)
    ).fetchone()
    conn.executemany(
        """
        INSERT OR IGNORE INTO faits (entreprise_id, champ, valeur, source, url_source)
        VALUES (?, ?, ?, ?, ?)
        """,
        [(entreprise_id, f.champ, f.valeur, f.source, f.url_source) for f in candidat.faits],
    )
    conn.commit()
    return deja_la is None


def charger(conn: sqlite3.Connection, statut: str, metier: str | None = None) -> list[Candidat]:
    """Entreprises à un statut donné, avec tous leurs faits."""
    requete = "SELECT id, cle, nom, metier FROM entreprises WHERE statut = ?"
    parametres: list[str] = [statut]
    if metier:
        requete += " AND metier = ?"
        parametres.append(metier)
    candidats = []
    for ligne in conn.execute(requete + " ORDER BY id", parametres).fetchall():
        faits = [
            Fait(f["champ"], f["valeur"], f["source"], f["url_source"])
            for f in conn.execute(
                "SELECT champ, valeur, source, url_source FROM faits "
                "WHERE entreprise_id = ? ORDER BY id",
                (ligne["id"],),
            )
        ]
        candidats.append(Candidat(ligne["cle"], ligne["nom"], ligne["metier"], faits))
    return candidats


def enregistrer_verification(
    conn: sqlite3.Connection,
    candidat: Candidat,
    statut: str,
    motif: str = "",
    email_contact: str = "",
) -> None:
    """Écrit le résultat de la vérification et les nouveaux faits sourcés."""
    conn.execute(
        """
        UPDATE entreprises
        SET statut = ?, motif = ?, email_contact = ?, maj_le = datetime('now')
        WHERE cle = ?
        """,
        (statut, motif, email_contact, candidat.cle),
    )
    enregistrer_candidat(conn, candidat)  # ajoute les faits ; le statut est conservé


def entreprise(conn: sqlite3.Connection, entreprise_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM entreprises WHERE id = ?", (entreprise_id,)).fetchone()


def premiere_au_statut(conn: sqlite3.Connection, statut: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM entreprises WHERE statut = ? ORDER BY id LIMIT 1", (statut,)
    ).fetchone()


def faits_de(conn: sqlite3.Connection, entreprise_id: int) -> list[Fait]:
    return [
        Fait(f["champ"], f["valeur"], f["source"], f["url_source"])
        for f in conn.execute(
            "SELECT champ, valeur, source, url_source FROM faits "
            "WHERE entreprise_id = ? ORDER BY id",
            (entreprise_id,),
        )
    ]


def changer_statut(conn: sqlite3.Connection, entreprise_id: int, statut: str) -> None:
    conn.execute(
        "UPDATE entreprises SET statut = ?, maj_le = datetime('now') WHERE id = ?",
        (statut, entreprise_id),
    )
    conn.commit()


def jeton_maquette(conn: sqlite3.Connection, entreprise_id: int) -> str | None:
    ligne = conn.execute(
        "SELECT jeton FROM maquettes WHERE entreprise_id = ?", (entreprise_id,)
    ).fetchone()
    return ligne["jeton"] if ligne else None


def enregistrer_maquette(
    conn: sqlite3.Connection, entreprise_id: int, jeton: str, cree_le: str, expire_le: str
) -> None:
    """Une regénération garde la même adresse mais repart pour 30 jours."""
    conn.execute(
        """
        INSERT INTO maquettes (entreprise_id, jeton, cree_le, expire_le) VALUES (?, ?, ?, ?)
        ON CONFLICT (entreprise_id) DO UPDATE SET cree_le = excluded.cree_le,
            expire_le = excluded.expire_le, supprimee_le = ''
        """,
        (entreprise_id, jeton, cree_le, expire_le),
    )
    conn.commit()


def maquettes_valables(conn: sqlite3.Connection, aujourd_hui: str) -> list[sqlite3.Row]:
    """Maquettes à garder en ligne : ni supprimées, ni arrivées à expiration."""
    return conn.execute(
        "SELECT entreprise_id, jeton FROM maquettes"
        " WHERE supprimee_le = '' AND expire_le > ? ORDER BY entreprise_id",
        (aujourd_hui,),
    ).fetchall()


def maquettes_a_supprimer(conn: sqlite3.Connection, aujourd_hui: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT entreprise_id, jeton FROM maquettes"
        " WHERE supprimee_le = '' AND expire_le <= ? ORDER BY entreprise_id",
        (aujourd_hui,),
    ).fetchall()


def retirer_maquette(conn: sqlite3.Connection, entreprise_id: int, aujourd_hui: str) -> bool:
    """Demande de suppression : la maquette expire aujourd'hui. Faux si elle n'existe pas."""
    curseur = conn.execute(
        "UPDATE maquettes SET expire_le = ? WHERE entreprise_id = ? AND supprimee_le = ''",
        (aujourd_hui, entreprise_id),
    )
    conn.commit()
    return curseur.rowcount == 1


def noter_suppression(conn: sqlite3.Connection, entreprise_id: int, aujourd_hui: str) -> None:
    conn.execute(
        "UPDATE maquettes SET supprimee_le = ?, url = '' WHERE entreprise_id = ?",
        (aujourd_hui, entreprise_id),
    )
    conn.commit()
    changer_statut(conn, entreprise_id, MAQUETTE_SUPPRIMEE)


def noter_publication(conn: sqlite3.Connection, entreprise_id: int, url: str) -> None:
    conn.execute("UPDATE maquettes SET url = ? WHERE entreprise_id = ?", (url, entreprise_id))
    conn.commit()
    changer_statut(conn, entreprise_id, EN_LIGNE)
