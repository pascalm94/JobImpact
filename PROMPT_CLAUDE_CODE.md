# Projet : Scoring d'exposition IA des métiers français (ROME)

## Contexte

On adapte au marché français l'outil de Josh Kale (https://github.com/JoshKale/jobs) qui cartographie l'exposition IA de 342 métiers américains (BLS). Notre version utilise les 532 fiches métier parent du ROME 4.0 (France Travail).

L'objectif final est de produire une application web interactive (treemap + graphiques) similaire à https://aissessment.aidoption.fr/jobs/ mais avec des données françaises : métiers ROME, effectifs INSEE/DARES, salaires France Travail.

## Données disponibles (déjà préparées dans `data/`)

| Fichier | Description |
|---|---|
| `rome_532_fiches_parent.json` | 532 fiches métier ROME avec description markdown complète (définition, savoir-faire, savoirs, contextes de travail). Le champ `markdown` est ce qui est envoyé au LLM. |
| `rome_effectifs_2018.json` | Effectifs estimés par code ROME (en milliers d'emplois, 2018), calculés à partir du croisement FAP→ROME. Servira de `surface` dans la treemap. |
| `rome_to_fap_mapping.json` | Table de correspondance ROME → codes FAP (Familles Professionnelles DARES). |
| `effectifs_fap_2018.json` | Effectifs bruts par FAP : 88 familles agrégées + 227 familles détaillées (source DARES, données 2018). |
| `rome_arborescence_simple.json` | Arborescence des 14 grands domaines ROME et 110 sous-domaines professionnels. |
| `scoring_results_test.json` | 10 fiches déjà scorées manuellement pour servir de référence de validation. |
| `joshkale_score.py` | Script original de Josh Kale (utilise OpenRouter/Gemini) — pour référence uniquement. |
| `joshkale_scores_us.json` | Les 342 scores US de Josh Kale — pour comparaison éventuelle. |

### Structure de `rome_532_fiches_parent.json`

```json
{
  "code_rome": "M1203",
  "intitule": "Comptable",
  "markdown": "# Comptable (M1203)\n\n## Définition\nLe Comptable assure...\n\n## Accès au métier\n...\n\n## Savoir-faire\n- ...\n\n## Savoirs\n- ...\n\n## Contextes de travail\n- ...",
  "tags": {
    "transition_eco": "Emploi Blanc",
    "transition_num": "N",
    "emploi_cadre": null,
    "emploi_reglemente": null
  },
  "char_count": 3926
}
```

### Structure de `rome_effectifs_2018.json`

```json
{
  "M1203": {
    "code_rome": "M1203",
    "intitule": "Comptable",
    "effectif_milliers": 498.0,
    "faps": [
      {"fap": "L1Z60", "effectif_part": 284.1, "nb_rome_partage": 1},
      {"fap": "L4Z81", "effectif_part": 153.6, "nb_rome_partage": 1},
      {"fap": "L5Z90", "effectif_part": 60.2, "nb_rome_partage": 9}
    ]
  }
}
```

## Étape 1 : Scoring IA (score_rome.py)

### Ce que fait le script

1. Lit les 532 fiches depuis `data/rome_532_fiches_parent.json`
2. Envoie le champ `markdown` de chaque fiche à l'API Anthropic avec le SYSTEM_PROMPT ci-dessous
3. Parse la réponse JSON (exposure 0-10 + rationale en français)
4. Sauvegarde les résultats de façon incrémentale dans `scores_rome.json` (reprise possible si interruption)
5. Affiche la progression et un résumé final (moyenne, distribution par score)

### Architecture technique

- **API** : Anthropic Python SDK (`pip install anthropic python-dotenv`)
- **Modèle** : `claude-sonnet-4-20250514` (bon rapport qualité/coût pour du scoring batch)
- **Temperature** : 0.2 (cohérence entre les scores)
- **max_tokens** : 300 (suffisant pour le JSON de réponse)
- **Concurrence** : Séquentiel avec un délai de 0.5s entre chaque appel (respecter les rate limits)
- **Cache** : Sauvegarder dans `scores_rome.json` après chaque score. Au redémarrage, skip les fiches déjà scorées.
- **Clé API** : Variable d'environnement `ANTHROPIC_API_KEY` (via fichier `.env` ou `export`)
- **Gestion d'erreurs** : Si une fiche échoue (timeout, parsing JSON raté, erreur API), logger l'erreur, continuer avec la suivante, et lister les erreurs en fin d'exécution. Implémenter 3 retries avec backoff exponentiel en cas d'erreur 429 ou 500.

### Prompt de scoring (SYSTEM_PROMPT)

```
Tu es un expert analyste évaluant l'exposition des métiers français à l'IA. On te donne la description détaillée d'un métier issu du ROME (Répertoire Opérationnel des Métiers et des Emplois) de France Travail.

Évalue l'**Exposition IA** globale de ce métier sur une échelle de 0 à 10.

L'Exposition IA mesure : dans quelle mesure l'IA va remodeler ce métier ? Considère à la fois les effets directs (l'IA automatisant des tâches actuellement faites par des humains) et les effets indirects (l'IA rendant chaque travailleur tellement productif que moins de personnes sont nécessaires).

Un signal clé est de savoir si le produit du travail est fondamentalement numérique. Si le métier peut être exercé entièrement depuis un bureau sur un ordinateur — rédaction, codage, analyse, communication — alors l'exposition IA est intrinsèquement élevée (7+), car les capacités de l'IA dans les domaines numériques progressent rapidement. À l'inverse, les métiers nécessitant une présence physique, des compétences manuelles ou une interaction humaine en temps réel dans le monde physique ont une barrière naturelle.

Utilise ces ancres pour calibrer ton score :

- **0–1 : Exposition minimale.** Le travail est presque entièrement physique, manuel, ou nécessite une présence humaine en temps réel dans des environnements imprévisibles. L'IA n'a essentiellement aucun impact sur le travail quotidien. Exemples : couvreur, paysagiste, maçon, marin-pêcheur.

- **2–3 : Exposition faible.** Travail principalement physique ou relationnel. L'IA peut aider sur des tâches périphériques (planification, paperasse) mais ne touche pas le cœur du métier. Exemples : électricien, plombier, pompier, aide-soignant.

- **4–5 : Exposition modérée.** Un mélange de travail physique/relationnel et de travail intellectuel. L'IA peut assister significativement la partie traitement de l'information mais une part substantielle du métier nécessite encore une présence humaine. Exemples : infirmier, policier, vétérinaire, chef de chantier.

- **6–7 : Exposition élevée.** Travail principalement intellectuel avec un certain besoin de jugement humain, de relations ou de présence physique. Les outils IA sont déjà utiles et les travailleurs utilisant l'IA peuvent être substantiellement plus productifs. Exemples : enseignant, manager, comptable, journaliste, chargé de clientèle.

- **8–9 : Exposition très élevée.** Le métier s'exerce presque entièrement sur ordinateur. Toutes les tâches cœur — rédaction, codage, analyse, conception, communication — sont dans des domaines où l'IA progresse rapidement. Le métier fait face à une restructuration majeure. Exemples : développeur informatique, graphiste, traducteur, analyste de données, juriste d'entreprise, rédacteur web.

- **10 : Exposition maximale.** Traitement d'information routinier, entièrement numérique, sans composante physique. L'IA peut déjà faire l'essentiel du travail aujourd'hui. Exemples : opérateur de saisie, téléprospecteur.

Réponds UNIQUEMENT avec un objet JSON dans ce format exact, sans autre texte :
{
  "exposure": <0-10>,
  "rationale": "<2-3 phrases en français expliquant les facteurs clés>"
}
```

### Format du fichier de sortie (scores_rome.json)

```json
[
  {
    "code_rome": "M1203",
    "intitule": "Comptable",
    "exposure": 7,
    "rationale": "Le travail du comptable est largement numérique : saisie d'écritures, rapprochements bancaires, déclarations fiscales..."
  }
]
```

### Arguments du script

```bash
python score_rome.py                      # scorer tout (reprend si interrompu)
python score_rome.py --start 0 --end 10   # tester sur les 10 premières fiches
python score_rome.py --force              # re-scorer même si déjà en cache
python score_rome.py --delay 1.0          # augmenter le délai entre appels
python score_rome.py --model claude-sonnet-4-20250514  # changer de modèle
```

### Estimation de coût

- 532 fiches × ~4000 chars input (~1000 tokens) + ~200 chars output (~50 tokens)
- Total : ~530K input tokens + ~27K output tokens
- Avec Claude Sonnet 4 ($3/M input, $15/M output) : ~$1.60 + ~$0.40 = **~$2**
- Durée estimée : ~5-10 min avec 0.5s de délai

### Validation

Après le scoring, comparer avec les 10 fiches test (`data/scoring_results_test.json`). Les scores doivent être cohérents à ±1 point près :

| Code | Métier | Score attendu |
|---|---|---|
| A1101 | Conducteur d'engins agricoles | ~1 |
| K1304 | Employé familial | ~1 |
| D1106 | Vendeur en alimentation | ~2 |
| N1101 | Cariste | ~3 |
| J1506 | Infirmier | ~4 |
| H1206 | Ingénieur R&D industrie | ~6 |
| F1104 | Dessinateur-projeteur BTP | ~7 |
| M1203 | Comptable | ~7 |
| E1101 | Community manager | ~8 |
| M1805 | Développeur informatique | ~9 |

## Étape 2 : Assemblage des données pour le frontend (build_site_data.py)

Une fois le scoring terminé, créer un script `build_site_data.py` qui fusionne :
- Les scores depuis `scores_rome.json`
- Les effectifs depuis `data/rome_effectifs_2018.json`
- L'arborescence depuis `data/rome_arborescence_simple.json`
- Les tags (transition numérique, emploi cadre, etc.) depuis `data/rome_532_fiches_parent.json`

Et produit un fichier `site/data.json` compact contenant pour chaque métier :

```json
{
  "code": "M1203",
  "title": "Comptable",
  "domain": "M",
  "domain_label": "Support à l'entreprise",
  "subdomain": "M12",
  "subdomain_label": "Comptabilité et gestion",
  "exposure": 7,
  "rationale": "...",
  "employment": 498.0,
  "tags": { "transition_num": "N", "emploi_cadre": null }
}
```

Ce fichier sera consommé par le frontend (treemap interactive, graphiques) qui sera développé dans une étape ultérieure.

## Étape 3 (ultérieure, hors scope) : Frontend interactif

Non inclus dans cette phase. Le frontend sera développé séparément pour reproduire une visualisation treemap similaire à celle de Josh Kale, avec les données françaises. Les données nécessaires seront dans `site/data.json`.

## Arborescence attendue du projet

```
scoring-rome-ia/
├── .env                              # ANTHROPIC_API_KEY=sk-...
├── score_rome.py                     # Étape 1 : scoring batch
├── build_site_data.py                # Étape 2 : assemblage données
├── scores_rome.json                  # Sortie du scoring (généré)
├── site/
│   └── data.json                     # Données assemblées (généré)
└── data/
    ├── rome_532_fiches_parent.json   # Fiches métier ROME
    ├── rome_effectifs_2018.json      # Effectifs par ROME
    ├── rome_to_fap_mapping.json      # Correspondance ROME → FAP
    ├── effectifs_fap_2018.json       # Effectifs FAP bruts
    ├── rome_arborescence_simple.json # Arborescence 14 domaines
    ├── scoring_results_test.json     # 10 scores de validation
    ├── joshkale_score.py             # Référence Josh Kale
    └── joshkale_scores_us.json       # 342 scores US
```

## Notes importantes pour Claude Code

- Le script `score_rome.py` est **déjà fourni** dans le package et est fonctionnel. Claude Code doit seulement y ajouter la logique de retry avec backoff exponentiel (3 retries sur erreurs 429/500/timeout) si elle est manquante.
- La priorité est de **lancer le scoring** : d'abord `python score_rome.py --start 0 --end 10` pour valider, puis `python score_rome.py` pour tout scorer.
- Ensuite, créer `build_site_data.py` pour assembler `site/data.json`.
- Ne PAS développer le frontend dans cette phase.
