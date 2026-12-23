# Devanture

Outil qui repère des petites entreprises d'Île-de-France sans site web ou avec un site très daté, prépare une maquette one-page et le message qui la propose.

Le projet est en **phase 0** : prouver que ça se vend avec 20 maquettes et un envoi manuel.

- [PRD.md](PRD.md) : objectifs, cible, offre, parcours et décisions ouvertes.
- [CLAUDE.md](CLAUDE.md) : règles de travail et règles non négociables (sources ouvertes uniquement, aucun envoi automatique, budget 0 €).

## Installation

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

## Utilisation

```bash
# Tout en une fois : sourcing de chaque métier, vérification (y compris les
# « à vérifier »), puis bilan.
python -m devanture lancer
python -m devanture lancer --metier coiffeur
```

Ou étape par étape :

```bash
# Cherche dans OpenStreetMap les coiffeurs d'Île-de-France avec un e-mail et sans site,
# et les enregistre dans data/devanture.sqlite (relançable sans doublon).
python -m devanture sourcer --metier coiffeur
```

```bash
# Vérifie chaque entreprise sourcée : répertoire des entreprises (active, diffusion,
# entrepreneur individuel), adresses personnelles écartées, domaine à son nom.
# Résultat : « vérifiée », « à vérifier » (doute, à trancher à la main) ou « exclue ».
python -m devanture verifier
# Après une correction, revérifier aussi les « à vérifier » :
python -m devanture verifier --revoir
# Fiche de la prochaine entreprise vérifiée : faits sourcés + choix de mise en page
# proposés par Claude Code (abonnement Pro, sans clé API), contrôlés automatiquement.
python -m devanture fiche
# Maquette de la prochaine fiche prête, dans data/site/<adresse aléatoire>/ :
# bandeau « Proposition non officielle », noindex, polices servies avec la page,
# contrôles automatiques (aucun chiffre sans source, pas de JavaScript, moins de 1 Mo).
python -m devanture maquette
# Mettre en ligne les maquettes valables sur Cloudflare Pages et supprimer celles
# qui ont 30 jours (site, anciens déploiements et copie locale) :
python -m devanture publier
# Retirer tout de suite la maquette d'une entreprise qui le demande :
python -m devanture retirer --id 2
# Envoi automatique depuis le Gmail dédié : repère les réponses, envoie les relances
# dues (une seule, à J+5) puis les premiers messages, 10 par jour au plus :
python -m devanture envoyer
# Variante manuelle : un brouillon par maquette en ligne, que tu envoies toi-même :
python -m devanture brouillons
# Une entreprise refuse : refus définitif, maquette retirée et site republié :
python -m devanture opposer --id 2 --note "réponse non merci"
# Tout enchaîner pour un métier, du sourcing aux brouillons (plafond hebdomadaire
# dans config.toml) :
python -m devanture lot --nombre 5            # tous les métiers de config.toml
python -m devanture lot --metier fleuriste   # un seul métier
# Compter les entreprises par métier, statut et motif (aucun nom affiché) :
python -m devanture bilan
```

Zone, métiers et plafonds se règlent dans `config.toml`. Le nom et l'e-mail
d'expéditeur vont dans `.env` (voir `.env.example`), jamais dans Git.

## Mise en ligne (Cloudflare Pages)

Il faut Node.js et un compte Cloudflare gratuit (sans carte bancaire). Une seule fois :

```bash
npx wrangler@4 login
```

`publier` crée au besoin le projet `devanture-maquettes` (nom dans `config.toml`), puis
envoie le dossier `data/publication`, qui ne contient que les maquettes valables. Chaque
maquette est servie sur `https://<projet>.pages.dev/<adresse aléatoire>/`, en `noindex`.
Cloudflare garde chaque ancien déploiement à sa propre adresse : `publier` les supprime,
pour qu'une maquette retirée ne reste lisible nulle part.

## Envoi depuis le Gmail dédié

Depuis le 23 décembre 2026, le code envoie lui-même, mais uniquement depuis un compte
Gmail gratuit créé pour Devanture (jamais l'adresse personnelle), au plus 10 messages
par jour (`[envoi]` dans `config.toml`). Dès qu'une entreprise répond, elle passe au
statut « a répondu » et l'automate ne lui écrit plus : c'est à toi de répondre. Il faut un mot de passe d'application Google (validation en deux étapes
activée), créé sur https://myaccount.google.com/apppasswords et copié dans `.env`
(`DEVANTURE_GMAIL_MOT_DE_PASSE_APPLI`). Le message est un gabarit fixe en texte brut
(`templates/messages/premier.txt.j2`) : expéditeur, origine de l'adresse, lien de la
maquette, prix (`[offre]` dans `config.toml`) et comment refuser. Aucun pixel de suivi.
Avant chaque brouillon, la liste d'opposition est vérifiée.

## Photos d'illustration

Une photo par métier, sans visage ni marque, libre de droits (Unsplash ou Pexels) :

```bash
pip install -e '.[outils]'
python scripts/ajouter_photo.py coiffeur photo.jpg --auteur "Nom" --source Unsplash \
    --url https://unsplash.com/photos/... --alt "Description de la photo"
```

La maquette l'affiche avec la légende « Photo d'illustration » et le crédit. Sans photo
pour un métier, la section n'apparaît pas.

## Identité de chaque maquette

Chaque métier a une famille de mise en page (`templates/<famille>/`) :

- **vitrine** (coiffeurs, commerces) : une devanture peinte, l'enseigne en lettres dorées ;
- **plaque** (plombiers, artisans) : une plaque émaillée et le numéro d'appel en très grand.

Dans sa famille, chaque entreprise reçoit une palette et une police de titre tirées de
son identifiant, parmi des choix faits à la main dans `config.toml` (`[identites.*]`).
Le tirage est stable : une entreprise garde la même identité d'une génération à l'autre.
Pour ajouter une variante, ajoute une palette ou une police dans `config.toml` ; un test
vérifie que chaque palette respecte le contraste AA. L'IA n'écrit que trois textes :
titre, phrase d'accroche et libellé du bouton.

## Vérifications

```bash
ruff check .
pytest
```
