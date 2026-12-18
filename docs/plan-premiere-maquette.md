# Plan : une seule maquette de bout en bout

Statut : **proposé, en attente de l'accord de Bastien.** Rien n'est codé.

But : produire une vraie maquette pour une vraie entreprise, avec le message prêt à envoyer à la main. On vérifie ainsi toute la chaîne avant d'en faire 20.

## Choix de départ

- **Segment A, coiffeurs.** OpenStreetMap donne directement les commerces `shop=hairdresser` qui ont une adresse e-mail (`email` ou `contact:email`) et aucun site (`website` absent). C'est le chemin le plus court vers un e-mail publié sans site.
- **Ce qui est hors du plan :** l'audit du segment B, Notion, Gmail, la planification hebdomadaire. Tout ça relève des phases suivantes ou de la maquette n° 2.

## Étapes

1. **Socle.** `pyproject.toml`, `config.toml` (zone, métiers, plafonds), base SQLite avec un statut par entreprise et une source par fait, `ruff` et `pytest`.
2. **Sourcer.** Requête Overpass sur l'Île-de-France, reprise d'Alizée (`osm.py`), limitée aux coiffeurs avec e-mail et sans site. Chaque e-mail est enregistré avec sa source (l'objet OSM).
3. **Vérifier.**
   - API Recherche d'entreprises : SIREN, entreprise active, exclusion des diffusions partielles, nature juridique.
   - Recherche de domaine : `nom-ville.fr` et `.com`, résolution DNS. En cas de doute, l'entreprise passe en « à vérifier ».
   - Adresse personnelle d'une entreprise individuelle : exclusion selon la décision n° 4.
4. **Fiche.** Claude Code (abonnement Pro, lancé à la main) écrit une fiche JSON, validée par un schéma. Chaque fait porte sa source ; un fait manquant devient « à compléter ».
5. **Maquette.** Un premier gabarit Jinja2 pour la famille « commerce de quartier ». Images Unsplash ou Pexels choisies à la main, avec leur licence notée. Bandeau « Proposition non officielle » et `noindex`.
6. **Contrôler.**
   - Tests pytest : bandeau, `noindex`, aucun fait sans source, page sous 1 Mo, téléphone visible.
   - Captures Playwright à 390 px et 1440 px, regardées avant de valider.
7. **Message.** Un texte en local, que Bastien copie dans Gmail. Un test vérifie qu'il contient l'expéditeur, l'origine des données et le moyen de refuser.
8. **Mettre en ligne.** Déploiement manuel sur Cloudflare Pages, à une adresse aléatoire. Il faut que Bastien crée le compte gratuit.

## Ce qu'on reprend d'Alizée Prospection

| Fichier | Usage | À changer |
|---|---|---|
| `sourcing/osm.py` | Analyse de la réponse Overpass, réessais et miroir de repli | Tags des métiers, zone Île-de-France au lieu d'un rayon, source de l'e-mail |
| `sourcing/enrich.py` | `is_usable_email`, `extract_email`, `find_contact_link` | Ajouter `robots.txt`, 1 requête par seconde, 5 pages au plus, URL source de chaque e-mail. Servira surtout au segment B |
| `qualification/dedupe.py` | Dédoublonnage par identifiant et domaine | Ajouter le SIREN comme clé |
| `notion_sync.py` | Upsert Notion | Seulement en phase 1 |
| Tests `test_osm`, `test_enrich`, `test_dedupe` | Copiés avec leur code | |

Non repris : `sourcing/places.py` (Google, interdit), `llm/` (Gemini et Groq), `qualification/score.py` et `outreach/messages.py` (propres au mariage et à l'ancienne IA).
