"""
Score l'exposition IA de chaque métier ROME français via l'API Anthropic.

Lit les descriptions markdown depuis data/rome_532_fiches_parent.json,
envoie chacune à Claude avec une grille de scoring, et collecte les scores.
Les résultats sont sauvegardés de façon incrémentale dans scores_rome.json.

Usage:
    python score_rome.py                    # scorer tout (reprend si interrompu)
    python score_rome.py --start 0 --end 10 # tester sur les 10 premières
    python score_rome.py --force            # re-scorer même si déjà en cache
"""

import argparse
import json
import os
import time
import anthropic
from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = "claude-sonnet-4-20250514"
OUTPUT_FILE = "scores_rome.json"

SYSTEM_PROMPT = """\
Tu es un expert analyste évaluant l'exposition des métiers français à l'IA. \
On te donne la description détaillée d'un métier issu du ROME (Répertoire \
Opérationnel des Métiers et des Emplois) de France Travail.

Évalue l'**Exposition IA** globale de ce métier sur une échelle de 0 à 10.

L'Exposition IA mesure : dans quelle mesure l'IA va remodeler ce métier ? \
Considère à la fois les effets directs (l'IA automatisant des tâches \
actuellement faites par des humains) et les effets indirects (l'IA rendant \
chaque travailleur tellement productif que moins de personnes sont nécessaires).

Un signal clé est de savoir si le produit du travail est fondamentalement \
numérique. Si le métier peut être exercé entièrement depuis un bureau sur un \
ordinateur — rédaction, codage, analyse, communication — alors l'exposition \
IA est intrinsèquement élevée (7+), car les capacités de l'IA dans les \
domaines numériques progressent rapidement. À l'inverse, les métiers \
nécessitant une présence physique, des compétences manuelles ou une \
interaction humaine en temps réel dans le monde physique ont une barrière \
naturelle.

Utilise ces ancres pour calibrer ton score :

- **0–1 : Exposition minimale.** Le travail est presque entièrement physique, \
manuel, ou nécessite une présence humaine en temps réel dans des \
environnements imprévisibles. L'IA n'a essentiellement aucun impact sur le \
travail quotidien. \
Exemples : couvreur, paysagiste, maçon, marin-pêcheur.

- **2–3 : Exposition faible.** Travail principalement physique ou relationnel. \
L'IA peut aider sur des tâches périphériques (planification, paperasse) mais \
ne touche pas le cœur du métier. \
Exemples : électricien, plombier, pompier, aide-soignant.

- **4–5 : Exposition modérée.** Un mélange de travail physique/relationnel et \
de travail intellectuel. L'IA peut assister significativement la partie \
traitement de l'information mais une part substantielle du métier nécessite \
encore une présence humaine. \
Exemples : infirmier, policier, vétérinaire, chef de chantier.

- **6–7 : Exposition élevée.** Travail principalement intellectuel avec un \
certain besoin de jugement humain, de relations ou de présence physique. Les \
outils IA sont déjà utiles et les travailleurs utilisant l'IA peuvent être \
substantiellement plus productifs. \
Exemples : enseignant, manager, comptable, journaliste, chargé de clientèle.

- **8–9 : Exposition très élevée.** Le métier s'exerce presque entièrement \
sur ordinateur. Toutes les tâches cœur — rédaction, codage, analyse, \
conception, communication — sont dans des domaines où l'IA progresse \
rapidement. Le métier fait face à une restructuration majeure. \
Exemples : développeur informatique, graphiste, traducteur, analyste de \
données, juriste d'entreprise, rédacteur web.

- **10 : Exposition maximale.** Traitement d'information routinier, \
entièrement numérique, sans composante physique. L'IA peut déjà faire \
l'essentiel du travail aujourd'hui. \
Exemples : opérateur de saisie, téléprospecteur.

Réponds UNIQUEMENT avec un objet JSON dans ce format exact, sans autre texte :
{
  "exposure": <0-10>,
  "rationale": "<2-3 phrases en français expliquant les facteurs clés>"
}\
"""


def score_occupation(client, text, model, max_retries=3):
    """Envoie une fiche métier à Claude et parse la réponse structurée.
    Retries avec backoff exponentiel en cas d'erreur API."""
    for attempt in range(max_retries):
        try:
            message = client.messages.create(
                model=model,
                max_tokens=300,
                temperature=0.2,
                system=SYSTEM_PROMPT,
                messages=[
                    {"role": "user", "content": text}
                ],
            )
            content = message.content[0].text.strip()

            # Nettoyer les éventuels code fences markdown
            if content.startswith("```"):
                content = content.split("\n", 1)[1]
                if content.endswith("```"):
                    content = content[:-3]
                content = content.strip()

            result = json.loads(content)

            # Validation basique du résultat
            assert "exposure" in result and "rationale" in result
            assert isinstance(result["exposure"], (int, float))
            assert 0 <= result["exposure"] <= 10

            return result

        except json.JSONDecodeError as e:
            if attempt < max_retries - 1:
                wait = 2 ** attempt
                print(f"JSON invalide, retry dans {wait}s...", end=" ", flush=True)
                time.sleep(wait)
            else:
                raise ValueError(f"Réponse non-JSON après {max_retries} tentatives: {content[:200]}")

        except anthropic.RateLimitError:
            wait = 2 ** (attempt + 2)  # 4s, 8s, 16s
            print(f"Rate limit, retry dans {wait}s...", end=" ", flush=True)
            time.sleep(wait)

        except anthropic.APIStatusError as e:
            if e.status_code >= 500 and attempt < max_retries - 1:
                wait = 2 ** (attempt + 1)
                print(f"Erreur serveur {e.status_code}, retry dans {wait}s...",
                      end=" ", flush=True)
                time.sleep(wait)
            else:
                raise


def main():
    parser = argparse.ArgumentParser(
        description="Score l'exposition IA des 532 métiers ROME français"
    )
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Modèle Claude (défaut: {DEFAULT_MODEL})")
    parser.add_argument("--start", type=int, default=0,
                        help="Index de début (défaut: 0)")
    parser.add_argument("--end", type=int, default=None,
                        help="Index de fin (défaut: tous)")
    parser.add_argument("--delay", type=float, default=0.5,
                        help="Délai entre appels en secondes (défaut: 0.5)")
    parser.add_argument("--force", action="store_true",
                        help="Re-scorer même si déjà en cache")
    args = parser.parse_args()

    # Charger les fiches
    with open("data/rome_532_fiches_parent.json", encoding="utf-8") as f:
        fiches = json.load(f)

    subset = fiches[args.start:args.end]

    # Charger les scores existants (cache)
    scores = {}
    if os.path.exists(OUTPUT_FILE) and not args.force:
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            for entry in json.load(f):
                scores[entry["code_rome"]] = entry

    print(f"Scoring de {len(subset)} métiers ROME avec {args.model}")
    print(f"Déjà en cache : {len(scores)}")
    print()

    errors = []
    client = anthropic.Anthropic()

    for i, fiche in enumerate(subset):
        code = fiche["code_rome"]

        if code in scores:
            continue

        print(f"  [{i+1}/{len(subset)}] {fiche['intitule']} ({code})...",
              end=" ", flush=True)

        try:
            result = score_occupation(client, fiche["markdown"], args.model)
            scores[code] = {
                "code_rome": code,
                "intitule": fiche["intitule"],
                **result,
            }
            print(f"exposure={result['exposure']}")
        except Exception as e:
            print(f"ERREUR: {e}")
            errors.append(code)

        # Sauvegarde incrémentale après chaque score
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(list(scores.values()), f, ensure_ascii=False, indent=2)

        if i < len(subset) - 1:
            time.sleep(args.delay)

    client.close()

    print(f"\nTerminé. {len(scores)} métiers scorés, {len(errors)} erreurs.")
    if errors:
        print(f"Erreurs : {errors}")

    # Statistiques
    vals = [s for s in scores.values() if "exposure" in s]
    if vals:
        avg = sum(s["exposure"] for s in vals) / len(vals)
        by_score = {}
        for s in vals:
            bucket = s["exposure"]
            by_score[bucket] = by_score.get(bucket, 0) + 1
        print(f"\nExposition moyenne sur {len(vals)} métiers : {avg:.1f}/10")
        print("Distribution :")
        for k in sorted(by_score):
            bar = "█" * by_score[k]
            print(f"  {k:>2}/10 : {bar} ({by_score[k]})")


if __name__ == "__main__":
    main()
