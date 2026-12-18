# Maquette « commerce de quartier » : photo d'illustration et lignes fantômes

Statut : proposé le 18 décembre 2026, en attente de l'accord de Bastien.

## Pourquoi

La première maquette réelle a deux grands cadres pointillés « À compléter » au milieu de
la page. Elle fait inachevée, alors qu'elle doit donner envie au coiffeur de l'acheter
dès l'ouverture. But : l'air d'un vrai site fini, sans rien inventer.

## Objectifs

- Une photo d'illustration du métier, chaleureuse, juste sous l'accueil.
- La section « Prestations et tarifs » montre la forme d'une vraie liste, sans contenu.
- Un seul appel « À compléter ensemble », au lieu de deux cadres vides.

## Non-objectifs

- Pas de photos propres à chaque salon : la règle 7 l'interdit sans accord écrit.
- Pas de recherche automatique de photos (API = clé, exclue par la règle 10).
- Pas de nouvelle famille de mise en page.

## Anti-objectifs (échec même si « ça marche »)

- Un visiteur croit que la photo montre l'intérieur du salon.
- Une prestation, un prix ou un avis apparaît sans source (règle 6).
- Une personne reconnaissable sur la photo (la licence ne couvre pas son image).
- La page dépasse 1 Mo ou le bouton d'appel n'est plus visible sans défiler sur mobile.

## Approches considérées

1. **Photo d'illustration et lignes fantômes** (choisie par Bastien). Plus chaleureux,
   honnête grâce à la légende.
2. Aucune photo, motif graphique en CSS : aucun risque de droits, mais plus froid pour
   un salon.

## Conception

- **Photos par métier, choisies à la main une fois**, rangées dans
  `assets/photos/<métier>/` avec un fichier `photo.toml` : fichier, auteur, URL de la
  page source, licence (Unsplash ou Pexels), date. Deux tailles WebP : 800 et 1600 px
  de large, 250 Ko au plus à elles deux. Critères : pas de visage, pas de logo ni de
  marque lisible, lumière naturelle, cohérente avec la palette.
- **Génération** : la photo du métier est copiée à côté de la maquette. Sans photo ou
  sans licence complète pour ce métier, la maquette garde l'ancien cadre « À compléter »
  (pas d'échec).
- **Bande photo** pleine largeur sous l'accueil, en `<img srcset>` avec `alt` descriptif,
  `loading="lazy"` et dimensions fixées (pas de saut de mise en page). Légende discrète :
  « Photo d'illustration · Auteur / Unsplash ».
- **Prestations** : quatre lignes fantômes (barre grisée pour le nom, barre courte pour
  le prix, filet entre les lignes), marquées `aria-hidden`, avec un texte pour lecteur
  d'écran. Au-dessus, une pastille « À compléter ensemble : vos prestations et vos
  tarifs ». Aucun mot de prestation.
- **Section « Le salon »** supprimée : la bande photo la remplace.
- **Contrôles et tests** : licence présente pour toute photo affichée (règle 7), légende
  « Photo d'illustration » présente, poids total sous 1 Mo, aucun chiffre sans source.
  Captures à 390 et 1440 px relues avant d'annoncer la fin.

## Laissé au constructeur

Taille exacte des barres fantômes, ratio de la bande photo (autour de 21:9 sur
ordinateur, 4:3 sur mobile), texte de l'`alt`.

## Reste à faire hors code

Choisir la photo du métier coiffeur : elle sera téléchargée sur le PC de Bastien, depuis
le navigateur, puis ajoutée au dépôt avec sa licence.
