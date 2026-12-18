# Photo d'illustration et lignes fantômes : plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remplacer les cadres « À compléter » de la maquette par une photo d'illustration du métier (licence notée) et une liste de prestations en lignes fantômes.

**Architecture:** Les photos vivent dans `assets/photos/<métier>/` avec un `photo.toml`. Un nouveau module `mockup/photos.py` les charge et les copie à côté de la maquette ; le gabarit les affiche si elles existent, sinon garde l'ancien cadre. Les contrôles vérifient légende et licence.

**Tech Stack:** Python 3.12, tomllib, Jinja2, pytest, ruff, Playwright (captures).

**Spec:** `docs/superpowers/specs/2026-12-18-maquette-photo-design.md`

## Global Constraints

- Deux tailles WebP, 800 et 1600 px de large, 250 Ko au plus à elles deux.
- Légende : « Photo d'illustration · Auteur / Source ».
- Licence obligatoire pour toute photo affichée (règle 7) : auteur, URL de la page source, licence.
- Aucun mot de prestation ni prix (règle 6). Page complète sous 1 Mo. Pas de JavaScript.
- Bouton d'appel visible sans défiler à 390 px.

## Review Focus

- `photo.toml` incomplet (licence ou auteur manquant) : pas de photo, ancien cadre, pas d'erreur.
- Photos trop lourdes (> 250 Ko) : pas de photo, message clair, pas d'échec de la maquette.
- Métier sans dossier photo (plombier) : ancien cadre.
- Nom d'auteur contenant des chiffres (« user123 ») : le contrôle « chiffres sans source » ne doit pas refuser la maquette.
- Fichier WebP déclaré mais absent : pas de photo.

---

### Task 1: Chargement et copie des photos

**Files:**
- Create: `src/devanture/mockup/photos.py`
- Modify: `config.toml` (`[chemins] photos = "assets/photos"`), `src/devanture/config.py` (`chemin_photos: Path`)
- Test: `tests/test_photos.py`

**Interfaces:**
- Produces: `Photo` (dataclass figée : `fichiers: dict[int, Path]` largeur → fichier, `auteur: str`, `source: str` (« Unsplash »), `url_source: str`, `licence: str`, `alt: str`, `ratio: tuple[int, int]`) ; `charger(dossier: Path, metier: str) -> Photo | None` ; `copier(photo: Photo, destination: Path) -> dict` qui renvoie `{"src", "srcset", "alt", "credit", "largeur", "hauteur"}` avec chemins relatifs `photos/<nom>` ; `POIDS_MAX_PHOTOS = 250_000`.

- [ ] Tests : `test_charge_une_photo_complete`, `test_sans_dossier_renvoie_none`, `test_licence_ou_auteur_manquant_renvoie_none`, `test_fichier_absent_renvoie_none`, `test_trop_lourde_renvoie_none`, `test_copier_renvoie_srcset_et_credit` (`credit == "Photo d'illustration · Auteur / Unsplash"`, `srcset == "photos/a-800.webp 800w, photos/a-1600.webp 1600w"`). Les WebP de test sont des octets factices.
- [ ] Les lancer : échec (module absent).
- [ ] Implémenter. Format de `photo.toml` : `auteur`, `source`, `url_source`, `licence`, `alt`, `ratio = [16, 9]`, `[fichiers] 800 = "x-800.webp"`, `1600 = "x-1600.webp"` (clés TOML en chaîne, converties en `int`).
- [ ] Les lancer : succès. `ruff check .`
- [ ] Commit.

### Task 2: Gabarit, contrôles et commande

**Files:**
- Modify: `templates/commerce-de-quartier/index.html.j2`, `src/devanture/mockup/generation.py`, `src/devanture/mockup/controles.py`, `src/devanture/__main__.py`
- Test: `tests/test_maquette.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `photos.charger`, `photos.copier` (Task 1).
- Produces: `generation.rendre(..., photo: dict | None = None)` et `generation.contexte(..., photo: dict | None = None)` ; `controles.erreurs_maquette(html, dossier, chiffres_autorises)` ajoute « légende de la photo absente » si `<img` sans « Photo d'illustration ».

- [ ] Tests : `test_bande_photo_avec_legende` (img avec `srcset`, `width`/`height`, `loading="lazy"`, légende), `test_sans_photo_garde_le_cadre`, `test_lignes_fantomes_sans_texte` (4 lignes `aria-hidden="true"`, pastille « À compléter ensemble », pas de section « Le salon »), `test_controle_refuse_une_image_sans_legende`, `test_maquette_avec_photo_de_bout_en_bout` (CLI, auteur « user123 » accepté, photos copiées dans `<jeton>/photos/`).
- [ ] Les lancer : échec.
- [ ] Implémenter. Bande pleine largeur sous l'accueil ; ratio 4:3 sous 52rem, 21:9 au-dessus (`aspect-ratio`, `object-fit: cover`). Lignes fantômes en CSS (barres `color-mix` du texte à 12 %). Le crédit rejoint `chiffres_autorises` dans `commande_maquette`.
- [ ] Les lancer : succès, puis toute la suite et `ruff check .`
- [ ] Captures 390 et 1440 px avec une photo de démonstration, relues : bouton d'appel visible sans défiler, rien ne déborde.
- [ ] Commit.

### Task 3: Photo du métier coiffeur (sur le PC de Bastien)

- [ ] Choisir sur Unsplash une photo sans visage ni marque lisible, accordée à la palette ; la télécharger, la convertir en WebP 800 et 1600 px (≤ 250 Ko au total).
- [ ] Écrire `assets/photos/coiffeur/photo.toml` (auteur, URL, « Licence Unsplash »).
- [ ] Commit et push des trois fichiers, puis `python -m devanture maquette --id 2`.
