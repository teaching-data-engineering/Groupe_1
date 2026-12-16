# Groupe_1 — Scraper Bandsintown

Collecte des concerts proposés par [Bandsintown](https://www.bandsintown.com) autour de Paris, transformation et enrichissement des données, prédiction de la popularité des événements, chargement dans BigQuery (GCP), puis mise à disposition par une API FastAPI.

**Membres :** Alexandre HAYOUN, Nguyen Huy Hoang, Doba Soro, Matis Boudelier

## Présentation du projet

**Objectif :** repérer à l'avance les concerts qui attireront du public. Une salle ou un organisateur peut ainsi mieux cibler sa promotion et anticiper l'affluence.

**Question posée :** un événement autour de Paris va-t-il atteindre au moins 10 RSVP (personnes qui signalent leur intérêt) ?

```
Bandsintown ──> scraper.py ──> data/raw/*.json ──> transform.py ──> CSV enrichi
                                                                       │
                                  ┌────────────────────────────────────┤
                                  ▼                                    ▼
                         model.py (prédiction)                 loader.py (BigQuery)
                                  │                                    │
                                  └──────────> API FastAPI <───────────┘
```

| Étape | Résultat |
|---|---|
| Collecte | 4444 événements, du 23/10 au 30/11/2026, dans 208 pages JSON |
| Enrichissement | Colonnes de date, type d'événement, popularité et coordonnées GPS (4440 événements géolocalisés) |
| Prédiction | Entraînement sur les événements passés : ROC-AUC de 0,797 sur les plus récents, contre 0,499 pour une référence naïve |
| Chargement | Table BigQuery `dataset_group_1.events_bandsintown`, 4444 lignes |
| API | 15 routes protégées par un token, avec pagination |
| Déploiement | Image Docker dans Artifact Registry, API en ligne sur Cloud Run : https://api-group-1-115951764807.europe-west1.run.app/docs |

## Sommaire

1. [Structure du repository](#structure-du-repository)
2. [Installation](#installation)
3. [Utilisation](#utilisation)
4. [Collecte des données](#collecte-des-données)
5. [Transformation et enrichissement](#transformation-et-enrichissement)
6. [Prédiction de la popularité](#prédiction-de-la-popularité)
7. [Chargement dans BigQuery](#chargement-dans-bigquery)
8. [API](#api)
9. [Notebooks](#notebooks)
10. [Tests](#tests)
11. [Docker et Cloud Run](#docker-et-cloud-run)
12. [En cas d'erreur](#en-cas-derreur)

## Structure du repository

```
Groupe_1/
├── bandsintown_scraper/        module Python
│   ├── __init__.py
│   ├── config.py               constantes du pipeline : API, en-têtes, délais, dossiers, réglages du modèle
│   ├── scraper.py              collecte des événements et sauvegarde des pages JSON brutes
│   ├── transform.py            nettoyage, enrichissement et géocodage → DataFrame pandas
│   ├── model.py                prédiction de la popularité des événements
│   └── loader.py               chargement des événements dans BigQuery
├── main.py                     point d'entrée en ligne de commande
├── api/                        API FastAPI (voir section « API »)
│   └── app/
│       ├── main.py             routes de l'API
│       ├── data_base.py        requêtes BigQuery, pagination et recherche d'artistes
│       └── security.py         vérification du token
├── notebooks/                  exploration et analyse du modèle (voir section « Notebooks »)
│   ├── 01_exploration.ipynb
│   └── 02_classification.ipynb
├── tests/                      tests automatiques (pytest)
│   ├── test_scraper.py
│   ├── test_transform.py
│   ├── test_model.py
│   └── test_loader.py
├── data/
│   ├── raw/                    pages brutes de l'API : page_001.json, page_002.json...
│   ├── cache/lieux.json        coordonnées GPS des salles déjà trouvées (Nominatim)
│   └── events_bandsintown.csv  résultat final : une ligne par événement
├── models/                     modèles entraînés (.joblib) et leurs rapports (.json). Seul le modèle final est versionné
├── credentials/                secrets, ignorés par git, à ne jamais commiter
│   └── gcp_key.json            clé du compte de service GCP
├── requirements.txt            dépendances du projet
├── requirements-dev.txt        dépendances pour les tests et les notebooks
├── requirements_API.txt        dépendances de l'API (installées dans l'image Docker)
├── Dockerfile                  recette de l'image Docker de l'API
└── .dockerignore               fichiers exclus de l'image : secrets, données, tests
```

Les pages brutes, le cache et le CSV sont versionnés : un membre du groupe qui fait `git pull` peut travailler sur les données sans refaire la collecte.

## Installation

**Python 3.13 requis** (vérifier avec `python --version`). Les dépendances s'installent dans un environnement virtuel `.venv`, propre au projet et ignoré par git. Toutes les commandes se lancent **depuis le dossier `Groupe_1`**.

```bash
py -3.13 -m venv .venv               # créer le .venv (une seule fois) ; Mac / Linux : python3.13 -m venv .venv
.venv\Scripts\activate               # l'activer : Windows (PowerShell), à chaque nouveau terminal
source .venv/bin/activate            #             Mac / Linux
pip install -r requirements.txt      # installer les dépendances (une seule fois)
pip install -r requirements-dev.txt  # en plus, pour les tests et les notebooks
pip install -r requirements_API.txt  # en plus, pour l'API
```

`git pull` récupère le code, les données et le modèle final, mais ni les bibliothèques, ni les secrets. Après un `git pull`, relancer `pip install` si un fichier `requirements` a changé. Les fichiers de `credentials/` se transmettent en privé.

Quand le `.venv` est activé, `(.venv)` apparaît au début de la ligne du terminal. Dans VS Code : Ctrl+Shift+P → « Python: Select Interpreter » → choisir `.venv`. Les nouveaux terminaux l'activent alors automatiquement.

> Si PowerShell refuse l'activation (« l'exécution de scripts est désactivée »), lancer une fois `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, ou utiliser directement `.venv\Scripts\python.exe main.py ...`.

## Utilisation

| Commande | Ce qu'elle fait | Requêtes |
|---|---|---|
| `python main.py --end-date 2026-11-30` | collecte d'aujourd'hui au 30/11, puis reconstruit le CSV | Bandsintown |
| `python main.py --start-date 2026-11-01 --end-date 2026-11-15` | collecte une période précise | Bandsintown |
| `python main.py --skip-scraping` | reconstruit le CSV à partir des pages déjà collectées | aucune |
| `python main.py --skip-scraping --enrich-online` | ajoute les coordonnées GPS des salles manquantes | Nominatim |
| `python main.py --skip-scraping --train` | entraîne le modèle de popularité | aucune |
| `python main.py --skip-scraping --load-bigquery` | charge les événements dans la table BigQuery (voir « Accès à GCP ») | BigQuery |
| `fastapi dev api/app/main.py` | lance l'API sur `http://127.0.0.1:8000` | BigQuery |
| `pytest` | lance les tests | aucune |
| `python main.py --help` | affiche toutes les options | aucune |

Le CSV `data/events_bandsintown.csv` est réécrit à chaque lancement de `main.py` : il faut le fermer s'il est ouvert dans Excel ou LibreOffice.

## Collecte des données

### La requête envoyée à Bandsintown

L'URL a été trouvée dans l'onglet *Network* des outils de développement du navigateur (F12), en faisant défiler la liste des concerts sur https://www.bandsintown.com/choose-dates/genre/all-genres : à chaque défilement, la page appelle cette API interne, qui renvoie du JSON.

```
GET https://www.bandsintown.com/choose-dates/fetch-next/upcomingEvents
```

| Paramètre | Exemple | Rôle |
|---|---|---|
| `date` | `2026-11-14T00:00:00,2026-11-14T23:59:59` | période : début et fin séparés par une virgule. Le scraper envoie un jour à la fois, de `--start-date` à `--end-date` |
| `page` | `1`, `2`, `3`… | numéro de la page (environ 36 événements par page), géré automatiquement |
| `latitude`, `longitude` | `48.85341`, `2.3488` | centre de la recherche : Paris (`PARIS_LATITUDE`, `PARIS_LONGITUDE`) |
| `genre_query` | `all-genres` | tous les genres musicaux (`GENRE_QUERY`) |

L'API renvoie les événements **autour** de ce point : on récupère donc aussi la banlieue (Montreuil, Pantin, Villepinte…).

Les en-têtes (`HEADERS` dans `config.py`) sont copiés depuis la requête du navigateur. `User-Agent`, `Accept`, `Accept-Encoding` et `Sec-Ch-Ua*` sont ajoutés par `curl_cffi` selon le navigateur imité :

```python
browser = random.choice(IMPERSONATE_BROWSERS)           # tiré au hasard une fois par collecte
with requests.Session(impersonate=browser) as session:  # garde les cookies d'une page à l'autre
    response = session.get(API_URL, headers=HEADERS, params=params)
```

### Fonctionnement

1. **Une page** (`scrap_one_page`) : une requête GET pour un jour et un numéro de page.
2. **Plusieurs pages** (`scrap_multiple_pages`) : parcourt les pages d'un jour et s'arrête sur :
   - une page vide : il n'y a plus de résultats ;
   - une page répétée : l'API renvoie en boucle une page déjà vue ce jour-là, sa limite est atteinte ;
   - la limite de 30 pages (`MAX_PAGE`).
3. **Tous les jours** (`scrap_all_events`) : l'API limite le nombre de pages par requête, donc chaque jour est collecté séparément, de la date de début à la date de fin. Si un jour atteint la limite, un avertissement signale que des événements peuvent manquer. Les pages 1 à 106 viennent d'une première version, qui collectait par périodes (voir « Limites »).
4. **Sauvegarde** (`save_json`, `move_pages_to_raw_dir`) : chaque page est enregistrée dès sa réception, d'abord dans un dossier temporaire. Quand la collecte se termine sans erreur, les pages sont déplacées dans `data/raw/`, numérotées à la suite des pages existantes. **Si le site bloque en cours de route, `data/` n'est pas modifié.**

Chaque page garde la réponse brute de l'API, avec les informations de la collecte :

```json
{
  "collectedAt": "2026-10-23",
  "startDate": "2026-10-23",
  "endDate": "2026-10-23",
  "page": 1,
  "events": [
    {
      "id": 109045633,
      "artistName": "The Soul Rebels",
      "title": "NFL Experience Paris presented by Wilson",
      "venueName": "Champ de Mars",
      "locationText": "Paris, France",
      "startsAt": "2026-10-23T10:00:00",
      "endsAt": "2026-10-23T13:00:00",
      "rsvpCountInt": 4,
      "...": "..."
    }
  ]
}
```

`collectedAt` est stocké dans le fichier, car la date de modification d'un fichier change à chaque `git clone` ou `git pull`.

### Éviter le ban

- **curl_cffi** au lieu de `requests` : il imite l'empreinte TLS d'un vrai navigateur. `requests` est bloqué par Cloudflare (erreur 403).
- **User-Agent aléatoire** : une version de Chrome est tirée au hasard dans `IMPERSONATE_BROWSERS` à chaque collecte, puis gardée pendant toute la collecte, dans une session qui renvoie les cookies de Cloudflare. Changer de navigateur à chaque requête, sans cookies, était détecté comme un robot. Firefox n'est pas dans la liste : son imitation est bloquée par Cloudflare.
- **Pause aléatoire** entre deux pages (`MIN_DELAY_SECONDS` à `MAX_DELAY_SECONDS`).
- **Erreur 429** (trop de requêtes) : le scraper attend le délai indiqué par le serveur (`DEFAULT_RETRY_AFTER_SECONDS` par défaut), puis redemande la même page.
- **Pas de proxy** : le réseau de l'université ne le permet pas.
- **Une collecte, puis tout le travail hors ligne** : la transformation et le modèle utilisent les pages sauvegardées (`--skip-scraping`).

### Collecter par petits morceaux

Si le site bloque (erreurs `429` puis `416`), on découpe la collecte avec `--start-date` et on lance les morceaux à intervalle :

```bash
python main.py --start-date 2026-10-23 --end-date 2026-10-31
python main.py --start-date 2026-11-01 --end-date 2026-11-15
python main.py --start-date 2026-11-16 --end-date 2026-11-30
```

Chaque morceau ajoute ses pages à la suite des pages existantes, sans rien effacer. Les morceaux peuvent être partagés entre les membres du groupe : chacun en lance un depuis son PC, donc avec sa propre adresse IP, puis commite ses nouvelles pages. Si deux membres créent le même numéro de page, git signale un conflit sur ce fichier : il suffit de renommer l'une des deux pages avec le numéro suivant libre.

## Transformation et enrichissement

`load_events_dataframe` (dans `transform.py`) lit toutes les pages de `data/raw/` dans l'ordre de collecte, garde les champs utiles et supprime les doublons par `id`, en gardant la **version la plus récente** de chaque événement (nombre de RSVP à jour). Elle ajoute ensuite les colonnes d'enrichissement. Aucune requête n'est envoyée à Bandsintown.

### Colonnes du CSV

| Colonne | Origine |
|---|---|
| `id`, `artiste`, `titre`, `lieu`, `localisation`, `debut`, `fin`, `nb_rsvp`, `url_evenement`, `streaming`, `watch_live_text` | champs de l'API, renommés (`FIELDS`) |
| `date_collecte` | date de collecte de la page |
| `fuseau_horaire` | fuseau horaire de l'événement (`timezone` dans l'API) |
| `ville` | ville de la salle, tirée de `localisation` (« PARIS », « Paris 19 Buttes-Chaumont » → « Paris ») |
| `jour_semaine`, `est_weekend`, `numero_semaine`, `mois`, `heure` | calculés à partir de `debut` |
| `jours_avant_evenement` | nombre de jours entre `date_collecte` et `debut` |
| `duree_heures` | `fin` moins `debut` (vide quand `fin` est absente) |
| `type_evenement` | `festival`, `soirée` ou `concert`, selon les mots-clés du titre (`EVENT_TYPE_PATTERNS`) |
| `popularite` | `aucune` (0 RSVP), `faible` (1 à 9), `moyenne` (10 à 99), `forte` (100 et plus) |
| `longitude`, `latitude` | coordonnées de la salle selon Nominatim (OpenStreetMap), cherchées en Île-de-France |
| `source_geocodage` | `salle` si la salle a été trouvée, `ville` si ce sont les coordonnées de la ville |

### Coordonnées GPS des salles

```bash
python main.py --skip-scraping --enrich-online
```

Les coordonnées sont cherchées avec Nominatim (1 requête par seconde), puis gardées dans `data/cache/lieux.json`. Seules les salles absentes du cache sont cherchées : la première fois, il faut compter 15 à 30 minutes ; ensuite, c'est instantané. Le cache est sauvegardé au fur et à mesure. En cas d'interruption (Ctrl+C, réseau coupé), relancer la commande reprend là où elle s'était arrêtée. Sans `--enrich-online`, ces colonnes sont remplies avec ce qui est déjà en cache.

### Modifier le nettoyage

Le CSV étant reconstruit à partir des pages brutes, on peut changer le nettoyage ou ajouter des colonnes **sans refaire la collecte** :

1. modifier `bandsintown_scraper/transform.py` ;
2. lancer `python main.py --skip-scraping` ;
3. vérifier `data/events_bandsintown.csv`.

- **Ajouter un champ de l'API :** ajouter une ligne `"nomDansLeJSON": "nom_de_colonne"` dans `FIELDS`. Les champs disponibles sont visibles dans `data/raw/page_001.json`.
- **Ajouter une colonne calculée :** ajouter le code dans `load_events_dataframe`, avant le `return`.
- **Voir le résultat sans écrire le CSV :** `python -m bandsintown_scraper.transform` (le `-m` est obligatoire).

## Prédiction de la popularité

**Question :** un événement va-t-il atteindre au moins 10 RSVP (`POPULARITY_THRESHOLD`) ? Le nombre utilisé est celui relevé à la date de collecte. C'est le cas d'environ 11 % des événements.

```bash
python main.py --skip-scraping --train
```

Le meilleur modèle est sauvegardé dans `models/popularite_<date>.joblib`, avec son rapport lisible `models/popularite_<date>.json` : métriques, hyperparamètres, variables et leur importance.

### Variables explicatives

| Variable | Construction |
|---|---|
| `jour_semaine`, `est_weekend`, `heure`, `mois` | date de l'événement |
| `jours_avant_evenement` | délai entre la collecte et l'événement |
| `type_evenement`, `streaming`, `a_un_titre` | nature de l'événement |
| `ville` | ville de la salle (villes de moins de 20 événements regroupées dans « autres ») |
| `distance_centre_km` | distance de la salle au centre de Paris, calculée à partir des coordonnées GPS |
| `nb_evenements_salle` | nombre d'événements de la salle dans les données |
| `nb_evenements_artiste` | nombre de dates de l'artiste dans les données. Élevé pour les spectacles répétés (comédies musicales, résidences), dont chaque date attire peu de RSVP : ce n'est **pas** une mesure de notoriété |

`nb_rsvp` et `popularite` sont exclues : elles sont calculées à partir de la cible, et les utiliser reviendrait à donner la réponse au modèle (fuite de données).

### Méthode

1. **Seuls les événements passés sont utilisés** (`select_past_events`) : le nombre de RSVP d'un événement à venir peut encore augmenter, sa réponse n'est donc pas connue. Ils sont triés par date, et les 20 % les plus récents forment le **jeu de test**. Le modèle apprend ainsi sur le passé et il est évalué sur les événements suivants, comme en situation réelle.
2. Pour chacun des trois modèles (régression logistique, random forest, gradient boosting), les **hyperparamètres sont choisis automatiquement** par `RandomizedSearchCV`. Il teste 20 combinaisons (`SEARCH_ITERATIONS`), chacune évaluée par **validation croisée** à 5 plis sur les 80 % restants. Les modèles sont pondérés (`class_weight="balanced"`) pour compenser le déséquilibre entre les classes.
   - **Les plages de recherche s'adaptent à la quantité de données.** La taille des feuilles, la profondeur des arbres et leur nombre de feuilles sont calculés à partir du nombre d'événements (`build_candidate_models`). Si une collecte passe de 4 000 à 10 000 événements, il n'y a rien à modifier.
   - **Le gradient boosting s'arrête tout seul** (arrêt précoce) quand ajouter des arbres n'améliore plus le score : son nombre d'arbres n'est pas cherché. Son `learning_rate` est fixé à 0,01.
3. Les trois modèles optimisés sont comparés sur leur ROC-AUC de validation croisée. Le meilleur est évalué **une seule fois** sur le jeu de test, face à une **référence naïve** qui tire au hasard en respectant les proportions.
4. L'**importance des variables** est mesurée par permutation : on mélange une variable et on regarde combien la performance baisse.

Encodage, imputation des valeurs manquantes et normalisation font partie d'un `Pipeline` scikit-learn : ils sont appris uniquement sur les données d'entraînement, et appliqués à l'identique aux nouvelles données. Le hasard est fixé (`RANDOM_STATE`). Les événements utilisés dépendent de la date de l'entraînement, qui est écrite dans le rapport JSON du modèle.

### Pourquoi ces choix

| Choix | Raison |
|---|---|
| Seuil de 10 RSVP | La médiane est à 0 RSVP, et 59 % des événements n'en ont aucun. Le seuil de 10 isole les 11 % d'événements qui sortent du lot, tout en gardant assez d'exemples pour apprendre |
| Régression logistique | Un modèle simple, qui sert de point de comparaison |
| Random forest et gradient boosting | Ils captent les effets non réguliers vus dans l'exploration, comme l'heure et la distance au centre |
| `class_weight="balanced"` | Une erreur sur un événement populaire compte plus. Le modèle en rate moins, au prix de plus de fausses alertes |
| ROC-AUC pour comparer les modèles | Il mesure la qualité du classement, quel que soit le seuil. L'exactitude serait trompeuse : répondre toujours « pas populaire » donnerait déjà 89 % de bonnes réponses |
| Référence naïve | Elle tire au hasard en respectant les proportions : elle montre le score obtenu sans rien apprendre |
| Garder les 12 variables | Elles sont peu nombreuses, et les modèles à base d'arbres se servent peu des variables inutiles. `mois`, `streaming`, `est_weekend` et `jours_avant_evenement` n'apportent rien de mesurable sur cette période |

### Résultats (entraînement du 06/11/2026)

Sur 4444 événements collectés, 1531 sont passés et 2913 sont à venir, donc exclus. L'entraînement porte sur 1224 événements (jusqu'au 02/11) et le test sur les 307 suivants (jusqu'au 05/11), dont 38 populaires.

| Modèle | Meilleurs hyperparamètres | ROC-AUC (validation croisée) |
|---|---|---|
| Régression logistique | `C=70.721` | 0,707 |
| **Random forest** | `n_estimators=249, max_depth=6, min_samples_leaf=1, max_features=0.5` | **0,844** |
| Gradient boosting | `max_leaf_nodes=31, min_samples_leaf=15, l2_regularization=0.006` (arrêt précoce) | 0,830 |

| Métrique (jeu de test) | Random forest | Référence naïve |
|---|---|---|
| ROC-AUC | **0,797** | 0,499 |
| F1 | **0,360** | 0,113 |
| Précision | 0,231 | 0,121 |
| Rappel | 0,816 | 0,105 |

- Le modèle retrouve environ 8 événements populaires sur 10 (rappel). Quand il prédit « populaire », il a raison environ 1 fois sur 4 (précision).
- Le ROC-AUC baisse entre la validation croisée (0,844) et le test (0,797) : prédire des événements futurs est plus difficile que prédire des événements mélangés dans le temps. Le test ne compte que 38 événements populaires, ce score reste donc approximatif.
- Variables les plus utiles : le **nombre d'événements de la salle**, l'**heure** de l'événement, la **distance au centre de Paris** et le **nombre de concerts de l'artiste**.
- **Choix du seuil :** au seuil de 0,5, le modèle privilégie le rappel. Au seuil de 0,7, la précision monte à 0,28 et le rappel descend à 0,71 (meilleur F1 parmi les seuils testés). Le seuil se règle selon l'usage.

### Lire les résultats

| Métrique | Ce qu'elle mesure | Résultat au seuil de 0,5 |
|---|---|---|
| ROC-AUC | La capacité à classer un événement populaire avant un événement qui ne l'est pas. 0,5 correspond au hasard, 1 à un modèle parfait | 0,797 |
| Précision | Parmi les événements annoncés populaires, la part qui l'est vraiment | 31 sur 134 annoncés (0,231) |
| Rappel | Parmi les événements vraiment populaires, la part retrouvée | 31 sur 38 (0,816) |
| F1 | Un compromis entre la précision et le rappel | 0,360 |

**Usage du modèle :** il sert à **classer** les événements, pour savoir lesquels regarder en premier. Parmi les 20 événements les mieux classés du test, 8 sont vraiment populaires (40 %, contre 12 % en moyenne dans le test). Il ne donne pas de certitude : environ 3 événements annoncés populaires sur 4 ne le sont pas.

### Essais écartés

Ces essais ont été faits à part, sur les 4444 événements, avec un découpage aléatoire. Leur code n'est pas dans le dépôt.

| Essai | Résultat | Décision |
|---|---|---|
| SMOTE et SMOTENC à la place de `class_weight` | ROC-AUC de validation croisée de 0,83 environ, contre 0,85. La précision monte au seuil de 0,5, mais le rappel baisse | Garder `class_weight` et régler le seuil de décision |
| Seuil de 50 RSVP au lieu de 10 | Seulement 131 événements populaires (3 %), dont 26 dans le test. Précision de 0,09 | Garder le seuil de 10 RSVP |

### Limites

- **Notoriété de l'artiste :** la popularité en dépend sûrement beaucoup, et les données ne la mesurent pas. Une vraie mesure (nombre de fans sur Bandsintown, écoutes…) pourrait améliorer les prédictions.
- **Une seule photo dans le temps :** les RSVP sont relevés à la date de collecte. Même pour les événements passés, 89 % ont été relevés avant la date de l'événement : leur nombre final de RSVP peut être plus élevé.
- **Peu de données passées :** le modèle ne porte que sur 1531 événements. Ce nombre augmentera avec le temps, à condition de refaire des collectes.
- **Collecte incomplète avant le 05/11 :** les événements du 23/10 au 04/11, sauf le 31/10, viennent de la première collecte par périodes, qui a pu en manquer. Ces pages sont gardées, car leurs événements sont réels et les dates passées ne pourraient sans doute plus être collectées.
- **Comptages :** `nb_evenements_salle` et `nb_evenements_artiste` sont calculés avant le découpage, sur l'entraînement et le test. Ils n'utilisent pas la cible, mais le test influence légèrement ces variables.
- **Validation croisée :** ses plis mélangent les dates, seul le jeu de test respecte l'ordre du temps.
- **Un indicateur indirect :** un RSVP est une intention déclarée sur une plateforme, pas un billet vendu.
- **Périmètre :** 5 semaines d'événements collectés, dont 2 semaines passées pour le modèle (du 23/10 au 05/11), dans une seule région.
- **Seuil de 0,7 :** il a été choisi en regardant le jeu de test, il reste donc indicatif.

## Chargement dans BigQuery

```bash
python main.py --skip-scraping --load-bigquery
```

Les événements enrichis (les mêmes que dans le CSV) sont chargés dans la table **`ai-technologies-ur2.dataset_group_1.events_bandsintown`**. Le dataset `dataset_group_1` (région `europe-west1`) est fourni par l'enseignant : c'est le seul où le compte du groupe peut écrire. On peut combiner les options, par exemple `python main.py --end-date 2026-11-30 --load-bigquery` pour collecter puis charger.

### Accès à GCP

Le code ne contient ni la clé ni son chemin : `get_bigquery_client` crée `bigquery.Client()`, qui trouve seul ses identifiants (Application Default Credentials). Le projet GCP est lu dans ces identifiants.

| Où | Identifiants utilisés |
|---|---|
| En local | la clé JSON du compte de service du groupe (`ur2-group-1`), indiquée par la variable `GOOGLE_APPLICATION_CREDENTIALS` |
| Sur Cloud Run | le service account attaché au service, sans aucun fichier |

En local :

1. placer la clé, telle quelle, dans `credentials/gcp_key.json`, et vérifier avec `git status` que `credentials/` n'apparaît pas : le dossier est ignoré par git ;
2. dans chaque nouveau terminal, depuis le dossier `Groupe_1` :

```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS = "credentials\gcp_key.json"
```

> **Ne jamais mettre la clé dans le code, dans un commit ou dans l'image Docker.** Elle donne accès au projet GCP : une fois publiée, n'importe qui pourrait s'en servir, et Google désactive souvent automatiquement les clés publiées.

Le dataset et la table sont écrits dans `loader.py` et `api/app/data_base.py`.

### Fonctionnement (`loader.py`)

- **Schéma explicite** (`BIGQUERY_SCHEMA`) : chaque colonne a son type (`INTEGER`, `STRING`, `DATETIME`, `DATE`, `FLOAT`, `BOOLEAN`) et une description visible dans la console BigQuery. La détection automatique de BigQuery se trompe sur les colonnes souvent vides comme `fin` ou `titre`.
- **Envoi direct du DataFrame** (`load_table_from_dataframe`), sans repasser par le CSV, ce qui évite les problèmes d'accents, de séparateurs et de dates.
- **Remplacement de la table à chaque chargement** (`WRITE_TRUNCATE`) : la table reflète toujours les dernières données, sans doublons, même si on relance plusieurs fois.

### Vérifier le chargement

Dans la console BigQuery (console.cloud.google.com → BigQuery → `dataset_group_1` → `events_bandsintown`), onglet « Aperçu », ou avec une requête :

```sql
SELECT COUNT(*) AS evenements, COUNTIF(nb_rsvp >= 10) AS populaires, MIN(debut) AS premier, MAX(debut) AS dernier
FROM `ai-technologies-ur2.dataset_group_1.events_bandsintown`
```

Contenu de la table : 4444 événements, du 23/10 au 30/11/2026, dont 504 populaires et 4440 avec leurs coordonnées GPS.

## API

L'API FastAPI lit les événements dans BigQuery, avec la fonction `run_query` de `data_base.py`.

### Lancer l'API

Il faut trois éléments :

1. la variable d'environnement `GOOGLE_APPLICATION_CREDENTIALS` : le chemin de la clé GCP, pour lire BigQuery (voir « Accès à GCP ») ;
2. la variable d'environnement `API_TOKEN` : le token de l'API (voir ci-dessous) ;
3. un modèle `.joblib` et son rapport `.json` dans `models/`, seulement pour la route de prédiction : `python main.py --skip-scraping --train`.

```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS = "credentials\gcp_key.json"
$env:API_TOKEN = "votre_token"
fastapi dev api/app/main.py
```

Les deux variables disparaissent à la fermeture du terminal : il faut les redéfinir dans chaque nouveau terminal.

L'API tourne alors sur `http://127.0.0.1:8000`, et la page `http://127.0.0.1:8000/docs` permet d'essayer chaque route. Laisser le terminal ouvert ; `Ctrl+C` arrête le serveur.

### Sécurité

Chaque requête doit envoyer un token, sinon l'API répond **403**. La fonction `verify_token` (`security.py`) est appliquée à toutes les routes par `FastAPI(dependencies=[Depends(verify_token)])`.

Le token n'est écrit dans aucun fichier du projet : il est lu dans la variable d'environnement `API_TOKEN` (`os.environ`). En local, on la crée dans le terminal avant de lancer l'API ; elle disparaît à la fermeture du terminal. Au déploiement, Cloud Run lit le secret et crée cette variable pour le conteneur. Le token se transmet en privé.

Pour générer un nouveau token :

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

| Où envoyer le token | Exemple |
|---|---|
| En-tête `X-Token` (conseillé) | `requests.get(url, headers={"X-Token": token})` |
| Paramètre d'URL (moins sécurisé : il reste dans l'historique et les logs) | `http://127.0.0.1:8000/events?token=votre_token` |
| Page `/docs` | champ `x-token` de chaque route, après « Try it out » |

```python
import os

import requests

token = os.environ["API_TOKEN"]
print(requests.get("http://127.0.0.1:8000/events", headers={"X-Token": token}).json())
```

### Routes

| Route | Paramètres | Ce qu'elle renvoie |
|---|---|---|
| `GET /` | | un message de test |
| `GET /events` | `page` | tous les événements |
| `GET /events/{event_id}` | | un événement précis |
| `GET /events/artist/{artistName}` | `page` | les événements d'un artiste. Accepte les majuscules, les accents, les caractères spéciaux et les fautes d'orthographe |
| `GET /events/by-venue` | | moyenne, médiane, min, max des RSVP et nombre d'événements par salle |
| `GET /events/popularity` | `popularite`, `page` | événements classés de `forte` à `aucune`, avec un filtre facultatif |
| `GET /events/predicted-attendance` | `date` (obligatoire) | événements d'une date, leur score de popularité selon le modèle et les 4 variables les plus importantes du dernier rapport (`importance_variables`) |
| `GET /events/streaming-vs-in-person` | | nombre d'événements en ligne et en présentiel |
| `GET /events/weekend` | `page` | événements du samedi et du dimanche |
| `GET /events/average-rsvp-by-type` | | statistiques des RSVP par type d'événement |
| `GET /events/upcoming` | `page` | événements des 7 prochains jours |
| `GET /events/rsvp-trend` | | total des RSVP par jour et moyenne glissante sur 7 jours |
| `GET /events/top-artists` | `critere` (`evenements` ou `rsvp`) | top 5 des artistes |
| `GET /events/by-timezone` | | nombre d'événements par fuseau horaire |
| `PUT /events/{event_id}` | événement en JSON | valide l'événement reçu, sans rien écrire dans BigQuery |

Exemples, à compléter avec le token :

```
http://127.0.0.1:8000/events?page=2&token=votre_token
http://127.0.0.1:8000/events/artist/muse?token=votre_token
http://127.0.0.1:8000/events/popularity?popularite=forte&page=2&token=votre_token
http://127.0.0.1:8000/events/predicted-attendance?date=2026-11-14&token=votre_token
http://127.0.0.1:8000/events/top-artists?critere=rsvp&token=votre_token
```

### Pagination

Les routes qui renvoient une liste d'événements sont paginées : 36 événements par page (`PAGE_SIZE`), avec le paramètre `?page=1`. La fonction `paginate_events` transforme ce numéro en `LIMIT` et `OFFSET` SQL et renvoie aussi des métadonnées :

```json
{
  "evenements": ["..."],
  "meta_data": {
    "page": 2,
    "total_pages": 124,
    "total_results": 4444,
    "results_per_page": 36,
    "next_page_url": "/events?page=3"
  }
}
```

`next_page_url` ne contient pas le token, pour ne pas le recopier dans les réponses.

### Choix techniques

- **Requêtes SQL paramétrées :** les valeurs saisies par l'utilisateur passent par `params` (`@event_id`, `@popularite`, `@artistes`), jamais directement dans le texte SQL, ce qui évite les injections SQL.
- **Recherche d'artiste tolérante :** `normalize_name` enlève les majuscules, les accents et les caractères spéciaux, puis `find_artists` cherche un nom identique, puis un nom qui contient la recherche, puis un nom proche (`difflib`).
- **Prévision d'affluence :** le modèle ne prédit pas un nombre de spectateurs. Il donne à chaque événement un score pour le seuil de 10 RSVP. Ce score sert à comparer les événements : ce n'est pas une vraie probabilité, à cause de `class_weight`. Pour une date déjà passée, le modèle a pu voir ces événements à l'entraînement : seuls les scores des dates à venir sont de vraies prédictions. La route calcule les comptages par salle et par artiste sur toute la table, alors que le modèle a appris sur les événements passés : ces scores sont donc à lire avec prudence.
- **Événements en approche :** le calcul part de la date du jour, car `jours_avant_evenement` est figé à la date de collecte.
- **Ordre des routes :** `/events/{event_id}` est déclarée après les routes fixes, sinon elle capterait `/events/weekend`, `/events/by-venue`, etc.

## Notebooks

Les notebooks servent à **explorer** les données et à **analyser** le modèle. Ils **importent** les fonctions du module (`load_events_dataframe`, `build_features`, `train_model`…) au lieu de recopier leur code, et n'envoient aucune requête à Bandsintown. Ils sont enregistrés avec leurs résultats et leurs graphiques : on peut les lire sur GitHub sans les exécuter.

| Notebook | Contenu |
|---|---|
| `01_exploration.ipynb` | distribution des RSVP, taux d'événements populaires selon l'heure, le jour, le type, la distance, la salle et l'artiste, qualité des données. Justifie les choix du modèle : seuil de 10 RSVP, variables, regroupement des villes |
| `02_classification.ipynb` | comparaison des modèles, résultats sur le jeu de test, matrice de confusion, précision et rappel selon le seuil, courbe ROC, importance des variables |

**Ouvrir un notebook :** dans VS Code, ouvrir le fichier `.ipynb`, choisir le noyau `.venv` en haut à droite, puis « Run All ». `02_classification.ipynb` met environ 1 minute à s'exécuter (entraînement du modèle). Relancé un autre jour, il donne d'autres chiffres, car de nouveaux événements deviennent passés.

**Lire les graphiques de l'exploration :** la ligne pointillée « moyenne 11 % » est la part d'événements populaires sur l'ensemble des données (504 sur 4444). Une barre au-dessus indique une catégorie plus souvent populaire que la moyenne.

**Ce que montre l'exploration :**
- l'heure est le signal le plus net : environ 17 % d'événements populaires à 19h-20h, contre 1 à 3 % après 21h ;
- les salles de 16 à 40 événements ont 16 % d'événements populaires et celles de plus de 40 événements 13 %, contre 4 à 8 % pour les salles de 15 événements ou moins ;
- l'effet de la distance au centre n'est pas régulier (6 % à moins de 2 km, 14 % entre 2 et 4 km, 15 % entre 4 et 6 km), d'où l'intérêt des modèles à base d'arbres ;
- les artistes qui ont beaucoup de dates (spectacles répétés, résidences) ont des événements **moins** populaires (moins de 1 % au-delà de 5 dates) ;
- le week-end n'est pas plus populaire que la semaine (10 % contre 12 %).

## Tests

```bash
pytest              # tous les tests
pytest -v           # avec le nom de chaque test
```

Les 23 tests utilisent de petites données inventées et des dossiers temporaires : ils n'envoient aucune requête (ni à Bandsintown, ni à BigQuery) et n'écrivent rien dans `data/` ni dans `models/`. Ils demandent `requirements-dev.txt`. L'API n'a pas de tests automatiques, car elle se connecte à BigQuery dès son démarrage. Les tests vérifient notamment :

- le scraper : requête sur un jour entier, erreur si le site refuse, fin des résultats, limite de l'API ;
- l'absence de fuite de données : `nb_rsvp` ne fait pas partie des variables ;
- que seuls les événements passés sont utilisés, et que le test porte sur les plus récents ;
- le calcul des distances et des comptages ;
- que le modèle fait mieux que la référence naïve ;
- que chaque modèle est optimisé et que le meilleur est bien retenu ;
- que le modèle et son rapport sont bien sauvegardés ;
- les règles de la transformation : type d'événement, ville, version la plus récente d'un événement ;
- le chargement BigQuery, avec un faux client : colonnes dans l'ordre du schéma, conversion des types, remplacement de la table.

## Docker et Cloud Run

L'API est mise en ligne sur Cloud Run : le code est empaqueté dans une image Docker, publiée dans Artifact Registry, puis exécutée par Cloud Run, qui lit BigQuery avec le service account du groupe.

```
Code + Dockerfile ──> image Docker ──> Artifact Registry (group-1) ──> Cloud Run (api-group-1) ──> BigQuery
```

| Ressource | Nom |
|---|---|
| Projet et région | `ai-technologies-ur2`, `europe-west1` |
| Image | `europe-west1-docker.pkg.dev/ai-technologies-ur2/group-1/api:v1` |
| Secret du token | `group-1-api-token` (Secret Manager), donné au code dans la variable `API_TOKEN` |
| Service account | `ur2-group-1@ai-technologies-ur2.iam.gserviceaccount.com` |
| Service Cloud Run | `api-group-1` |

### L'image

- **`Dockerfile`** : part de `python:3.13-slim` (la version du `.venv` où le modèle a été entraîné), installe `requirements_API.txt`, copie `api/`, `bandsintown_scraper/` et `models/`, puis lance `uvicorn api.app.main:app --host 0.0.0.0 --port 8080` avec un utilisateur sans droits particuliers.
- **Dépendances avant le code :** Docker garde en cache les couches inchangées. Comme `requirements_API.txt` est copié et installé avant le code, modifier le code ne relance pas l'installation des bibliothèques.
- **`.dockerignore`** : la clé GCP, les fichiers `.json` (sauf les rapports du modèle, lus par la route de prédiction), les données, les notebooks, les tests et `.git` n'entrent jamais dans l'image.
- **`scikit-learn==1.9.1`** est épinglé dans `requirements_API.txt` : un modèle `.joblib` ne se recharge correctement qu'avec la version de scikit-learn qui l'a créé.
- **Aucun secret dans l'image :** le token vient de la variable `API_TOKEN`, et BigQuery utilise les identifiants par défaut de Google (voir « Accès à GCP »).

### Construire et tester en local

Docker Desktop doit être lancé. Depuis le dossier `Groupe_1` :

```powershell
docker build --platform linux/amd64 -t europe-west1-docker.pkg.dev/ai-technologies-ur2/group-1/api:v1 .
docker run --rm -p 8080:8080 --memory 512m `
  -e API_TOKEN=token_de_test `
  -e GOOGLE_APPLICATION_CREDENTIALS=/key.json `
  -v "${PWD}\credentials\gcp_key.json:/key.json:ro" `
  europe-west1-docker.pkg.dev/ai-technologies-ur2/group-1/api:v1
```

La page `http://localhost:8080/docs` affiche alors l'API. En local seulement, la clé est montée dans le conteneur en lecture seule (`-v`) : elle n'est pas dans l'image. `--memory 512m` reproduit la limite de mémoire de Cloud Run : l'API utilise environ 190 Mo, prédiction comprise. `Ctrl+C` arrête le conteneur.

Sans `GOOGLE_APPLICATION_CREDENTIALS` ni `-v`, le conteneur s'arrête au démarrage avec `DefaultCredentialsError` : il n'a aucune identité Google. Ce problème n'existe pas sur Cloud Run, qui donne au conteneur l'identité du service account.

### Publier l'image dans Artifact Registry

```powershell
gcloud auth configure-docker europe-west1-docker.pkg.dev   # une seule fois par PC
docker push europe-west1-docker.pkg.dev/ai-technologies-ur2/group-1/api:v1
gcloud artifacts docker images list europe-west1-docker.pkg.dev/ai-technologies-ur2/group-1
```

`configure-docker` autorise Docker à utiliser le compte connecté à `gcloud`. Le nom de l'image indique où elle est publiée : `région-docker.pkg.dev/projet/dépôt/image:tag`. Pour une nouvelle version, utiliser un nouveau tag (`v2`, `v3`...) plutôt que de réécrire `v1`.

### Déployer sur Cloud Run

Le token est stocké dans Secret Manager (`group-1-api-token`), jamais dans le code ni dans l'image. Puis :

```powershell
gcloud run deploy api-group-1 `
  --region europe-west1 `
  --image europe-west1-docker.pkg.dev/ai-technologies-ur2/group-1/api:v1 `
  --service-account ur2-group-1@ai-technologies-ur2.iam.gserviceaccount.com `
  --set-secrets API_TOKEN=group-1-api-token:latest `
  --cpu 0.5 --memory 512Mi --concurrency 1 `
  --min-instances 0 --max-instances 1 `
  --allow-unauthenticated
```

| Option | Rôle |
|---|---|
| `--service-account` | identité du conteneur : c'est elle qui lit BigQuery et le secret, sans fichier de clé |
| `--set-secrets API_TOKEN=group-1-api-token:latest` | Cloud Run lit la dernière version du secret et la donne au code dans la variable `API_TOKEN` |
| `--cpu 0.5 --memory 512Mi --concurrency 1` | tailles imposées par le cours, à ne pas augmenter : le projet est facturé |
| `--min-instances 0 --max-instances 1` | le service s'éteint sans trafic et ne dépasse jamais une instance, ce qui borne le coût |
| `--allow-unauthenticated` | URL publique : le token est la seule protection de l'API |

Il n'y a pas de `--set-env-vars` : le code ne lit aucune autre variable. Le secret est lu au démarrage du conteneur : après une nouvelle version du token, relancer la même commande `gcloud run deploy`.

**URL de l'API :** https://api-group-1-115951764807.europe-west1.run.app (Swagger : `/docs`). Le token se transmet en privé, jamais dans une URL partagée.

Avec `--min-instances 0`, la première requête après une période sans trafic prend quelques secondes : le service redémarre.

### Vérifier et dépanner

Console Google Cloud → Cloud Run → `api-group-1` : coche verte, révision avec 100 % du trafic, CPU 0,5, mémoire 512 Mi, service account `ur2-group-1`, et `API_TOKEN` lié au secret. Les erreurs Python apparaissent dans l'onglet « Journaux ».

| Symptôme | Cause probable |
|---|---|
| `failed to start and listen on the port` | l'application plante au démarrage : lire l'erreur dans les journaux |
| erreur sur le secret (`not found`, `permission denied`) | le secret n'a pas de version activée, ou son nom est mal écrit dans `--set-secrets` |
| `Permission denied` sur le service account | ce n'est pas `ur2-group-1` |
| `denied` ou `unauthorized` au `docker push` | `gcloud auth configure-docker` n'a pas été lancé |
| 403 avec le bon token | le token envoyé diffère de la dernière version du secret |

## En cas d'erreur

| Message | Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: No module named 'curl_cffi'` (ou `sklearn`) | le `.venv` n'est pas activé, ou les dépendances ne sont pas installées | `.venv\Scripts\activate` puis `pip install -r requirements.txt` |
| `ModuleNotFoundError: No module named 'bandsintown_scraper'` | la commande n'est pas lancée depuis `Groupe_1` | `cd` dans le dossier `Groupe_1` |
| `Collecte interrompue : ... échec (403) ... Just a moment...` | Cloudflare détecte un robot | attendre, ou changer de réseau. `data/` n'a pas été modifié |
| `Collecte interrompue : ... échec (416)` | Bandsintown bloque temporairement l'adresse IP | attendre (parfois plusieurs heures), changer de réseau (partage de connexion du téléphone) ou collecter par petits morceaux. En attendant, travailler avec `--skip-scraping` |
| `429 (trop de requêtes), pause de ... s` | trop de requêtes en peu de temps | rien à faire : le scraper attend puis réessaie |
| `nominatim.openstreetmap.org/search injoignable` | le réseau bloque Nominatim, ou le service est en panne | relancer `--enrich-online` plus tard ou depuis un autre réseau. Le CSV est quand même écrit |
| `PermissionError` sur `events_bandsintown.csv` | le CSV est ouvert dans Excel ou LibreOffice | fermer le fichier et relancer |
| `Chargement BigQuery impossible : identifiants GCP introuvables` ou `DefaultCredentialsError` | la variable `GOOGLE_APPLICATION_CREDENTIALS` n'est pas définie dans ce terminal | `$env:GOOGLE_APPLICATION_CREDENTIALS = "credentials\gcp_key.json"` puis relancer (voir « Accès à GCP ») |
| `Chargement BigQuery impossible : 403 ... Access Denied` | le compte n'a pas le droit d'écrire dans ce dataset | vérifier que le dataset utilisé est bien `dataset_group_1` |
| `No module named 'google'` | les dépendances BigQuery ne sont pas installées | `pip install -r requirements.txt` |
| `No matching distribution found for pandas>=3.0.6` | la version de Python est trop ancienne | installer Python 3.13 et recréer le `.venv` |
| `The scipy install you are using seems to be broken` | installation abîmée, souvent parce que le `.venv` est dans OneDrive | `python -m pip install --force-reinstall --no-cache-dir scipy`, ou recréer le `.venv` hors de OneDrive |
| `'fastapi' n'est pas reconnu` | le `.venv` n'est pas activé, ou les dépendances de l'API manquent | activer le `.venv`, puis `pip install -r requirements_API.txt` |
| `La variable d'environnement API_TOKEN est absente` au lancement de l'API | le token n'est pas défini dans ce terminal | `$env:API_TOKEN = "votre_token"` puis relancer (voir « Sécurité ») |
| `ERR_CONNECTION_REFUSED` dans le navigateur | l'API n'est pas lancée | lancer `fastapi dev api/app/main.py` et laisser le terminal ouvert |
| `{"detail":"Token absent ou invalide"}` | le token est absent ou incorrect | envoyer le bon token (voir « Sécurité ») |
| `{"detail":"Aucun modèle : ..."}` | aucun modèle dans `models/` | `git pull` pour récupérer le modèle final, ou `python main.py --skip-scraping --train`, puis redémarrer l'API |
| `Internal Server Error` sur la route de prédiction | le rapport `.json` du dernier modèle manque | relancer `python main.py --skip-scraping --train`, puis redémarrer l'API |
