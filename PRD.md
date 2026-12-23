# PRD : Devanture (nom de code provisoire)

Version 0.4, 18 décembre 2026 : décisions 1 à 7 prises (section 13) ; contact uniquement par e-mail, prix de lancement validés, Île-de-France, aucune dépense hors abonnement Claude Pro.

## 1. En bref

Devanture repère des petites entreprises sans site web, ou avec un site très vieux ou moche. Il fabrique pour chacune une maquette one-page soignée, puis prépare le message qui la propose à la vente. Bastien relit un lot par semaine. Tout le reste est automatique.

**Deux objectifs :**
1. Un revenu d'appoint.
2. Un projet vitrine pour la reconversion dev. Le code, les tests et la documentation doivent donc être montrables.

**Contrainte n°1 : le temps.** AuditFlash s'est arrêté par manque de temps. Toute fonction qui ajoute du travail hebdomadaire doit se justifier.

## 2. Cible

Par ordre de priorité :

| Segment | Signal | Condition pour être contacté |
|---|---|---|
| A. Sans site web | Aucun site trouvé après double vérification | Une adresse e-mail professionnelle publiée ailleurs que sur un site |
| B. Site très vieux ou moche | Note d'audit sous le seuil | Une adresse e-mail professionnelle publiée sur le site ou ailleurs |

**L'e-mail est le seul canal.** Le segment A en publie rarement un : il donnera donc moins de prospects, même s'il reste prioritaire. Sans adresse publiée, l'entreprise est classée « sans contact » et aucune maquette n'est créée. Ne jamais deviner une adresse.

- **Zone :** Île-de-France. Toute la région dès la phase 0, pour trouver assez d'entreprises avec un e-mail publié.
- **Métiers :** en phase 0, moitié artisans du bâtiment (secteur que Bastien connaît), moitié commerces avec vitrine (coiffeurs, garages, etc.), puis on garde le meilleur.
- **Exclus :** chaînes et franchises, professions réglementées (santé, droit), entreprises fermées, entreprises en diffusion partielle au répertoire Sirene ou opposées à l'usage commercial de leurs données.

## 3. Offre et prix

Tarifs de lancement, réservés aux 3 premiers clients :

| Offre | Prix | Contenu |
|---|---|---|
| Essentiel | 190 € | One-page, textes adaptés, mobile, bouton d'appel, mentions légales, 1 série de retouches |
| Plus | 290 € | Essentiel + jusqu'à 3 pages ou une galerie de réalisations, 2 séries de retouches |
| Suivi mensuel | 10 €/mois, sans engagement | Hébergement, HTTPS, surveillance, 1 petite modification par mois (30 min max) |

- Le client achète le nom de domaine à son nom et en reste propriétaire. Bastien n'avance rien.
- Sans suivi mensuel, le client reçoit ses fichiers et gère lui-même son hébergement.
- Contrepartie demandée pour le prix de lancement : un avis honnête et l'autorisation de montrer le site dans le portfolio.
- Hors forfait : logo, e-mails professionnels, boutique en ligne, réservation, référencement continu.
- Après 3 ventes : 290 €, 490 € et 15 €/mois.

## 4. Phases

### Phase 0 : prouver que ça se vend
- 20 maquettes, jusqu'à 10 du segment A et le reste du segment B, fabriquées avec Claude Code (abonnement Pro) et des scripts simples.
- Tout envoi est manuel.
- **Continuer si :** au moins 1 vente, ou au moins 3 réponses sérieuses.
- **Sinon :** changer une seule variable (métier, prix ou message) et refaire 20. Deux échecs d'affilée : on arrête, et le projet reste dans le portfolio.
- À mesurer : part des entreprises avec un e-mail publié, par segment ; temps par maquette, part des limites Pro consommée, réponses, ventes, motifs de refus.

### Phase 1 : automatiser jusqu'à la relecture
> 21 décembre 2026 : Bastien lance la phase 1 et une partie de la phase 2 (commande `lot`, brouillons Gmail, oppositions), avec une offre de lancement à 149 €, nom de domaine compris la première année. La relance n'est pas encore codée.

Sourcing, vérification, audit, maquette et message tournent seuls une fois par semaine. Bastien valide, corrige ou rejette chaque dossier.

### Phase 2 : automatiser l'envoi et le suivi
Après validation du lot : création des brouillons Gmail que Bastien envoie, une relance maximum, traitement des oppositions.
> 23 décembre 2026 : Bastien choisit l'envoi automatique depuis un Gmail gratuit dédié, 10 messages par jour au plus, une relance à J+5 sans réponse, arrêt de l'automate dès qu'une entreprise répond (règle 2 du CLAUDE.md modifiée).

### Phase 3 : livraison
Passage d'une maquette validée à un site client : vraies photos, textes définitifs, domaine, mise en ligne, mentions légales.

## 5. Parcours automatisé

1. **Sourcer.** OpenStreetMap pour les commerces ; API Recherche d'entreprises (code NAF + code postal) pour les artisans. Dédoublonner.
2. **Vérifier.** L'absence de site dans la source ne prouve rien. Faire une deuxième recherche indépendante ; en cas de doute, classer « à vérifier ».
3. **Auditer** (segment B). Captures mobile et ordinateur, contrôles techniques, puis note visuelle par IA.
4. **Chercher l'e-mail, puis trier.** Sources : OpenStreetMap, site existant, mentions légales, annuaires qui autorisent cette collecte. Noter la source de chaque adresse. Sans e-mail, s'arrêter là. Garder les 5 meilleurs dossiers par semaine, plafond à ajuster selon les limites Pro.
5. **Établir la fiche.** Faits vérifiés avec leur source : nom, métier, adresse, téléphone, services, couleurs.
6. **Créer la maquette** à partir de la fiche.
7. **Contrôler.** Tests automatiques : affichage, liens, faits sourcés, mentions obligatoires.
8. **Rédiger** l'e-mail, avec le lien vers la maquette.
9. **Relire.** Bastien valide, corrige ou rejette.
10. **Envoyer et suivre.** Réponse, refus, vente, suppression.

## 6. Exigences

### Audit
Note sur 100, avec une justification lisible par critère :

| Critère | Points |
|---|---|
| Lisible et utilisable sur mobile | 25 |
| Qualité visuelle, impression d'ancienneté | 30 |
| Contact visible (téléphone, adresse, devis) | 20 |
| HTTPS, vitesse, liens cassés | 15 |
| Contenu à jour et compréhensible | 10 |

Prospect retenu sous 45/100. Seuil à régler en phase 0 en comparant 20 notes de l'IA à celles de Bastien.

### Maquette
- Elle ne doit pas ressembler à un modèle générique : une famille de mise en page par type de métier (au moins 3 à terme ; 2 en phase 0 : « vitrine » pour les commerces, « plaque » pour les artisans), et dans chaque famille une palette et une police tirées de l'entreprise parmi des choix faits à la main (décidé le 19 décembre 2026).
- Nom, métier et couleurs de l'entreprise ; photos libres de droits. Ni logo ni photo de l'entreprise sans son accord.
- Aucun avis, chiffre, label ou ancienneté inventé. Information manquante : zone « à compléter ».
- Bandeau visible : « Proposition non officielle réalisée par [nom], sans lien avec l'entreprise », avec lien de suppression.
- Adresse impossible à deviner, non indexée, supprimée après 30 jours ou sur demande.

### Messages
- Courts, en français, signés par Bastien, avec un constat exact sur l'entreprise.
- Identité de l'expéditeur, origine des données, moyen simple et gratuit de refuser, lien vers la politique de confidentialité.
- Aucun pixel de suivi.
- Une relance maximum. Aucun contact après un refus.
- Pas de SMS, pas d'automate d'appel.

### Relecture
Un écran ou une base Notion affiche côte à côte l'ancien site, la maquette et le message, avec trois choix : valider, corriger, rejeter. Un rejet demande un motif, réutilisé pour améliorer les consignes.

## 7. Technique

| Besoin | Choix | Raison |
|---|---|---|
| Pipeline | Python | Réutilise Alizée Prospection, cohérent avec CS50P |
| Données | SQLite | Simple, gratuit, suffisant |
| Captures et tests | Playwright | Captures mobile/ordinateur et contrôles |
| Maquettes | HTML/CSS statique, gabarits Jinja2 | Rapide, sans maintenance |
| Hébergement | Cloudflare Pages, adresse gratuite en `pages.dev` | Fichiers statiques servis gratuitement ; 100 projets max par compte |
| Relecture | Notion | Déjà intégré dans Alizée Prospection |
| Planification | Tâche planifiée locale de l'app Claude, hebdomadaire | Comprise dans l'abonnement, accès aux fichiers locaux ; ordinateur allumé requis |
| IA | Claude Code avec l'abonnement Pro, sans clé API | Aucun coût supplémentaire |
| E-mail | Brouillons dans le Gmail de Bastien | Gratuit, envoi humain |

Toutes les maquettes partagent un seul projet Cloudflare. Chaque site client a le sien.

## 8. Budget : 0 € hors abonnement

| Poste | Solution gratuite | Limite |
|---|---|---|
| IA | Claude Pro, déjà payé | Limites partagées avec tout l'usage de Claude |
| Hébergement | Cloudflare Pages | 100 projets par compte |
| Nom de domaine | Adresse `pages.dev` | Moins professionnel |
| E-mail | Gmail personnel, envoi manuel | Petits volumes uniquement |
| Données, code, relecture | Sources ouvertes, GitHub, Notion gratuits | |

- **Aucune dépense automatique :** pas de clé API et crédits d'utilisation supplémentaires désactivés. Quand la limite Pro est atteinte, le travail s'arrête et reprend plus tard.
- **Première dépense autorisée :** un nom de domaine, après la première vente.
- Les règles d'usage de l'abonnement peuvent changer : les revérifier avant la phase 1.

## 9. Indicateurs

- Temps de Bastien : 1 heure par semaine maximum hors livraison client.
- Temps de livraison : 4 heures maximum par client.
- Maquettes validées sans correction : 70 % ou plus.
- Faux « sans site » : moins de 5 %.
- Réponses, ventes et refus, par segment et par métier.
- Part des entreprises avec un e-mail publié, par segment.
- Part des limites Pro consommée par maquette.

## 10. Règles et risques

| Risque | Réponse |
|---|---|
| Conditions Google | Aucune donnée Google Places ni scraping de Google Maps. Les usages autorisés dans l'EEE n'incluent pas la recherche de prospects. |
| Prospection par e-mail | Uniquement des professionnels, sur leur activité, avec droit de refus. Priorité aux adresses génériques (contact@, info@). Entrepreneur individuel avec adresse personnelle : aucun contact. |
| Opposition Sirene | Exclure les entreprises en diffusion partielle. |
| Trop peu d'e-mails dans le segment A | Compléter avec le segment B ; changer de métier si moins de 5 entreprises contactables par semaine. |
| E-mails en spam | 5 e-mails par jour maximum, envoyés à la main. Domaine dédié avec SPF, DKIM et DMARC si le volume augmente. |
| Droits sur photos et logos | Images libres jusqu'à l'accord écrit du client. |
| Concurrence (Thyonix, Leadodo, etc.) | Qualité des maquettes, français, interlocuteur joignable. |
| Limites Pro atteintes | Lots de 5 par semaine, lancés à une heure creuse ; contrôles techniques faits par scripts, sans IA. |
| Support qui s'accumule | Forfait limité, pas de WordPress, sites statiques. |

Ce document n'est pas un avis juridique. Faire relire le modèle d'e-mail et la politique de confidentialité avant la phase 2.

## 11. Avant la première facture

- [ ] Vérifier les démarches administratives personnelles nécessaires avant de facturer.
- [ ] Créer la micro-entreprise.
- [ ] Préparer devis, facture et conditions de vente.
- [ ] Vérifier l'utilité d'une assurance responsabilité civile professionnelle.

## 12. Hors périmètre

Boutiques en ligne, WordPress, référencement continu, réseaux sociaux, revente de l'outil à d'autres agences, prospection hors de France.

## 13. Décisions ouvertes

Relevées le 18 décembre 2026. Chaque point porte une proposition.

### Décidées le 18 décembre 2026 (propositions validées par Bastien)

1. **Nom définitif du projet.** Proposition : garder « Devanture » jusqu'à la première vente.
2. **Deuxième recherche « sans site ».** Le parcours exige une vérification indépendante, mais aucune source n'est choisie, et Google est exclu. Proposition : croiser OpenStreetMap, l'API Recherche d'entreprises et une recherche de domaine (nom + ville en `.fr`/`.com`, résolution DNS) ; tout doute part en « à vérifier », vérifié à la main en phase 0.
3. **Annuaires autorisés pour trouver les e-mails.** Aucun n'est listé. Proposition : en phase 0, seulement OpenStreetMap, le site existant et ses mentions légales ; ajouter un annuaire seulement après lecture de ses conditions.
4. **Adresse « personnelle » d'un entrepreneur individuel.** La règle existe, pas le critère. Beaucoup d'artisans utilisent une adresse Gmail ou Orange. Proposition : exclure les adresses de la forme prénom.nom chez un fournisseur grand public pour une entreprise individuelle ; accepter contact@, info@ et les adresses au nom de l'entreprise.
5. **Métiers exacts de la phase 0.** Proposition : 2 métiers seulement, par exemple plombier-chauffagiste (NAF 43.22A) et coiffeur (tag OSM `shop=hairdresser`), pour comparer des résultats nets.
6. **Nom d'expéditeur avant la micro-entreprise.** Le message doit identifier l'expéditeur et le bandeau cite « [nom] ». Proposition : prénom, nom et une adresse Gmail dédiée au projet, plutôt que le Gmail personnel.
7. **Politique de confidentialité et lien de suppression.** Exigés dans chaque message et sur chaque maquette, mais pas encore écrits ni hébergés. Proposition : une page statique sur le même projet Cloudflare, et une demande de suppression par simple réponse à l'e-mail.

### À trancher pendant la phase 0

8. **Source des images libres.** Proposition : Unsplash ou Pexels téléchargées à la main en phase 0, licence notée dans la fiche, sans API.
9. **Outil de relecture en phase 0.** Notion n'est utile qu'à partir de la phase 1. Proposition : en phase 0, un dossier par entreprise (fiche, maquette, message) relu en local.
10. **Mise en ligne et expiration des maquettes.** Un seul projet Cloudflare, adresse aléatoire, suppression à 30 jours : il faut un script qui redéploie sans les maquettes expirées. Proposition : le prévoir dès la première mise en ligne, et `noindex` par en-tête `_headers` et balise meta.
11. **Seuil d'audit à 45/100.** Déjà prévu : calibrer sur 20 sites notés par Bastien et par l'IA.

### À vérifier avant la phase 1

12. **Claude Code planifié avec l'abonnement Pro.** Vérifier que l'usage automatisé hebdomadaire reste permis par les conditions de l'abonnement (déjà noté en section 8).
