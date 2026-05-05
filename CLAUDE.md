# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Purpose

AI exposure scoring system for French occupations using the ROME 4.0 taxonomy (532 parent occupation categories from France Travail). Adapts Josh Kale's US jobs exposure mapping to the French labor market. Each occupation is scored 0–10 on AI exposure, then assembled into a consolidated JSON for frontend visualization (treemap + charts).

## Two-Step Pipeline

**Step 1 — Score occupations via Claude API:**
```bash
python score_rome.py                      # Score all 532 occupations (~$2, ~10 min)
python score_rome.py --start 0 --end 10  # Test on first 10 (validate before full run)
python score_rome.py --force             # Re-score already-cached occupations
python score_rome.py --delay 1.0         # Increase delay between API calls
```

**Step 2 — Assemble data for frontend:**
```bash
python build_site_data.py                # Merges scores + employment + hierarchy → site/data.json
```

## Architecture

```
data/rome_532_fiches_parent.json   → score_rome.py → scores_rome.json
                                                           ↓
data/rome_effectifs_2018.json      → build_site_data.py → site/data.json
data/rome_arborescence_simple.json ↗
```

- **`score_rome.py`**: Loops through 532 occupations, sends each markdown fiche to Claude, parses `{exposure: 0-10, rationale}` JSON response. Saves incrementally after each occupation (resume-safe). Uses `.env` for `ANTHROPIC_API_KEY`. Model: `claude-sonnet-4-20250514`, temperature 0.2.
- **`build_site_data.py`**: Merges `scores_rome.json` with employment numbers and ROME hierarchy (14 domains A–P, 110 subdomains). Outputs one record per occupation with `code`, `title`, `domain`, `subdomain`, `exposure`, `rationale`, `employment`, `tags`.
- **`site/data.json`**: 412 KB, 532 records sorted by domain/subdomain/code — the sole input for the web frontend.

## Key Data Files

| File | Purpose |
|------|---------|
| `data/rome_532_fiches_parent.json` | Source: 532 occupations with full markdown descriptions |
| `data/rome_effectifs_2018.json` | Employment numbers (thousands, INSEE/DARES) |
| `data/rome_arborescence_simple.json` | 14 domains + 110 subdomains hierarchy |
| `data/scoring_results_test.json` | 10 reference scores for validation (expected ranges) |
| `scores_rome.json` | Generated: incremental scoring output |
| `site/data.json` | Generated: final merged data for frontend |

## Scoring Rubric

The 0–10 AI exposure scale is defined in `PROMPT_CLAUDE_CODE.md` with anchor examples. The 10 validation occupations in `data/scoring_results_test.json` give expected score ranges — run `--start 0 --end 10 --force` and compare against those ranges before running the full batch.

## Dependencies

```
anthropic >= 0.30.0
python-dotenv >= 1.0.0
```

API key must be set in `.env` as `ANTHROPIC_API_KEY`.
