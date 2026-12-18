"""Décide, pour chaque candidat, s'il est contactable, douteux ou exclu.

Ordre des contrôles :
1. retrouver l'entreprise au répertoire : par nom et code postal, sinon par adresse et
   métier, sinon autour de sa position ;
2. l'exclure si elle est fermée, en diffusion partielle (règle 5) ou opposée à
   l'usage commercial de ses données ;
3. vérifier que son activité correspond au métier ;
4. écarter les adresses personnelles d'entrepreneur individuel (règle 4) ;
5. chercher un site : e-mail sur un domaine propre, ou domaine à son nom.
Tout doute donne « à vérifier », jamais « vérifiée ».
"""

from __future__ import annotations

from dataclasses import dataclass, field

from devanture.base import A_VERIFIER, EXCLUE, VERIFIEE
from devanture.config import Metier
from devanture.modeles import Candidat, Fait
from devanture.verify import adresses, domaines, recherche_entreprises
from devanture.verify.domaines import Resoudre
from devanture.verify.recherche_entreprises import Chercher


@dataclass
class Resultat:
    statut: str
    motif: str = ""
    email_contact: str = ""
    faits: list[Fait] = field(default_factory=list)


def verifier(
    candidat: Candidat,
    metier: Metier,
    chercher: Chercher | None = None,
    resoudre: Resoudre | None = None,
) -> Resultat:
    code_postal = candidat.valeur("code_postal")
    lat, lon = candidat.valeur("latitude"), candidat.valeur("longitude")
    adresse = candidat.valeur("adresse")
    if code_postal:
        trouvees = recherche_entreprises.trouver(candidat.nom, code_postal, chercher)
        if not trouvees and adresse:
            trouvees = recherche_entreprises.trouver_par_adresse(
                adresse, code_postal, metier.naf, chercher
            )
    elif lat and lon:
        trouvees = recherche_entreprises.trouver_pres(candidat.nom, lat, lon, metier.naf, chercher)
    else:
        return Resultat(A_VERIFIER, "ni code postal ni position dans OpenStreetMap")
    sirens = {e.siren for e in trouvees}
    if not sirens:
        return Resultat(A_VERIFIER, "introuvable au répertoire des entreprises")
    if len(sirens) > 1:
        return Resultat(A_VERIFIER, f"{len(sirens)} entreprises possibles au répertoire")
    e = trouvees[0]

    def fait(champ: str, valeur: str) -> Fait:
        return Fait(champ, valeur, recherche_entreprises.SOURCE, e.url)

    faits = [fait("siren", e.siren), fait("nom_officiel", e.nom_officiel), fait("naf", e.naf)]

    if not e.active:
        return Resultat(EXCLUE, "entreprise fermée", faits=faits)
    if e.diffusion_partielle:
        return Resultat(EXCLUE, "diffusion partielle au répertoire Sirene", faits=faits)
    if e.opposition_commerciale:
        return Resultat(EXCLUE, "opposée à l'usage commercial de ses données", faits=faits)
    if e.naf not in metier.naf:
        return Resultat(A_VERIFIER, f"activité {e.naf} différente du métier", faits=faits)

    emails = [f.valeur for f in candidat.faits if f.champ == "email"]
    utilisables = adresses.adresses_utilisables(
        emails, candidat.nom, e.entrepreneur_individuel, e.dirigeants
    )
    if not utilisables:
        return Resultat(EXCLUE, "adresse personnelle d'entrepreneur individuel", faits=faits)

    propres = [adresses.domaine(m) for m in utilisables if not adresses.est_grand_public(m)]
    if propres:
        return Resultat(
            A_VERIFIER, f"e-mail sur le domaine {propres[0]} : site possible", faits=faits
        )
    existant = domaines.domaine_existant(candidat.nom, candidat.valeur("ville"), resoudre)
    if existant:
        return Resultat(A_VERIFIER, f"le domaine {existant} existe : site possible", faits=faits)

    return Resultat(VERIFIEE, email_contact=utilisables[0], faits=faits)
