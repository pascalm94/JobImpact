"""
Assemble les données de scoring ROME pour le frontend interactif.

Fusionne :
- scores_rome.json          (scores IA + rationales)
- data/rome_effectifs_2018.json  (effectifs en milliers)
- data/rome_arborescence_simple.json  (14 domaines + 110 sous-domaines)
- data/rome_532_fiches_parent.json    (tags transition_num, emploi_cadre…)

Produit : site/data.json
"""

import json
import os

SCORES_FILE    = "scores_rome.json"
EFFECTIFS_FILE = "data/rome_effectifs_2018.json"
ARBO_FILE      = "data/rome_arborescence_simple.json"
FICHES_FILE    = "data/rome_532_fiches_parent.json"
OUTPUT_FILE    = "site/data.json"


def build_lookup_arbo(arbo):
    """Construit deux dicts code→libellé : domaines (1 lettre) et sous-domaines (3 cars)."""
    domains = {}
    subdomains = {}
    for domain in arbo:
        domains[domain["code"]] = domain["libelle"]
        for sd in domain.get("sous_domaines", []):
            subdomains[sd["code"]] = sd["libelle"]
    return domains, subdomains


def main():
    # Charger les sources
    with open(SCORES_FILE, encoding="utf-8") as f:
        scores_list = json.load(f)
    scores = {s["code_rome"]: s for s in scores_list}

    with open(EFFECTIFS_FILE, encoding="utf-8") as f:
        effectifs = json.load(f)

    with open(ARBO_FILE, encoding="utf-8") as f:
        arbo = json.load(f)

    with open(FICHES_FILE, encoding="utf-8") as f:
        fiches_list = json.load(f)
    fiches = {f["code_rome"]: f for f in fiches_list}

    domains, subdomains = build_lookup_arbo(arbo)

    os.makedirs("site", exist_ok=True)

    output = []
    missing_scores = []
    missing_effectifs = []

    for code, score in scores.items():
        fiche = fiches.get(code, {})
        effectif_data = effectifs.get(code, {})

        # Domaine = première lettre du code ROME (ex: "M")
        domain_code = code[0]
        # Sous-domaine = 3 premiers caractères (ex: "M12")
        subdomain_code = code[:3]

        employment = effectif_data.get("effectif_milliers")
        if employment is None:
            missing_effectifs.append(code)

        tags = fiche.get("tags", {})

        entry = {
            "code":            code,
            "title":           score["intitule"],
            "domain":          domain_code,
            "domain_label":    domains.get(domain_code, domain_code),
            "subdomain":       subdomain_code,
            "subdomain_label": subdomains.get(subdomain_code, subdomain_code),
            "exposure":        score["exposure"],
            "rationale":       score.get("rationale", ""),
            "employment":      employment,
            "tags": {
                "transition_num": tags.get("transition_num"),
                "emploi_cadre":   tags.get("emploi_cadre"),
            },
        }
        output.append(entry)

    if missing_effectifs:
        print(f"Avertissement : {len(missing_effectifs)} métiers sans effectifs "
              f"(seront null dans le JSON) : {missing_effectifs[:5]}{'...' if len(missing_effectifs) > 5 else ''}")

    # Trier par domaine puis sous-domaine
    output.sort(key=lambda x: (x["domain"], x["subdomain"], x["code"]))

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"site/data.json généré : {len(output)} métiers")
    print(f"Taille du fichier : {os.path.getsize(OUTPUT_FILE) / 1024:.0f} Ko")

    # Résumé par domaine
    domain_counts = {}
    for e in output:
        d = e["domain"]
        domain_counts[d] = domain_counts.get(d, 0) + 1
    print("\nRépartition par domaine :")
    for d in sorted(domain_counts):
        label = domains.get(d, d)[:50]
        print(f"  {d} : {domain_counts[d]:>3} métiers — {label}")


if __name__ == "__main__":
    main()
