# Ambulatory Care Formulary Quick-Check

> **Live Interactive Demo:** [https://finchtuna.github.io/formulary-checker/](https://finchtuna.github.io/formulary-checker/) *(zero install — opens on desktop or mobile)*  
> **2-Minute Walkthrough (Cap):** `[Add Cap recording link here]`

## Problem & Clinical Context
In outpatient ambulatory care clinics, prescribers and clinical pharmacists routinely lose hours — and patients abandon therapies — when a prescription triggers an avoidable Prior Authorization (PA) or fails a plan's brand-only Labeler Restriction (for example, dispensing generic *Breyna* instead of brand *Symbicort* on California Medi-Cal Rx). This tool converts the official 42,365-row DHCS Medi-Cal Rx Approved NDC List and Contract Drugs List (CDL) into a fast, offline-ready cheat sheet across four core chronic disease states (**Type 2 Diabetes**, **Hypertension**, **Hyperlipidemia**, and **Asthma**) plus a full 2,776-generic lookup.

## Guardrails & Flow
Rather than asking an LLM to guess formulary coverage, every status badge is computed deterministically from official payer files and gated by a 3-layer verification suite before deployment:

```text
DHCS Approved NDC List (42,365 rows) + CDL Code I Rules
        │
        ▼
  catalog/diseases.json        ← Plan-agnostic clinical catalog (145 drugs, route regex filters)
        │
        ▼
  adapters/medi_cal_rx.py      ← Isolated plan adapter (emits standardized window.PLANS bundle)
        │
        ▼
  tests/verify_plan.py         ← 3-layer automated guardrail gate (must pass before publish)
        │
        ▼
  index.html / app.js          ← Plan-agnostic static UI (0 backend, offline-capable)
```

- **Layer 1 — Schema & Catalog Integrity:** Verifies 1:1 parity against `catalog/diseases.json`, valid PA status enums, non-empty prescriber guidance, exact `XXXXX-XXXX-XX` NDC formatting, and accurate status tallies.
- **Layer 2 — Clinical Safety & Route-Leak Guard:** Blocks cross-route contamination (e.g., *QNASL* nasal spray leaking into Asthma inhalers, weight-loss *Wegovy*/*Zepbound* leaking into T2DM, or inhaled *Afrezza* mixing into injectable regular insulin) and rejects any status-vs-NDC contradiction (such as marking a drug `No PA` when `noPaNdcs == 0` or when a CDL Code I / Labeler Restriction applies).
- **Layer 3 — Clinical Spot-Checks & Bundle Lint:** Asserts 14 high-risk real-world Medi-Cal Rx prescribing traps (*Symbicort* vs. *Breyna*, *Airsupra*, *Trelegy*, *Repatha* vs. *Praluent*, *Exforge HCT* vs. *Tribenzor*, *Mounjaro*, *Glumetza 1,000 mg*, *Afrezza* vs. *Humulin R*) and syntax-checks all generated JS bundles.

## Inspect Before & After (`/sample_data`)
Reviewers can inspect real raw inputs and generated outputs in two clicks without running any code:
- **Raw Input Excerpt:** [`sample_data/01_input_dhcs_excerpt.csv`](sample_data/01_input_dhcs_excerpt.csv) — Real DHCS NDC rows showing brand-only labeler restrictions (*Symbicort* vs. *Breyna*), a nasal-spray route-leak hazard (*QNASL* vs. *QVAR*), and shared-generic formulation splits (*Humulin R* vs. *Afrezza*).
- **Structured Output:** [`sample_data/02_output_structured_formulary.json`](sample_data/02_output_structured_formulary.json) — Exact normalized JSON produced by `adapters/medi_cal_rx.py` for those cases.
- **Verification & Guardrail Log:** [`sample_data/03_output_guardrail_verification.txt`](sample_data/03_output_guardrail_verification.txt) — Passing 3-layer audit output plus a negative test showing the guardrail catching an injected route leak and status contradiction.

## Architecture (4 Small Buckets)
| Bucket | Files | Purpose |
| --- | --- | --- |
| 1. Shared Catalog | `catalog/diseases.json` | Plan-independent chronic-care drug list & route filters |
| 2. Plan Adapter & Rules | `adapters/medi_cal_rx.py`, `plans/medi_cal_rx_rules.json` | Payer-specific ETL + Code I / UM rules (`LR`, `QL`, `AL`) |
| 3. Verification Suite | `tests/verify_plan.py` | Reusable 3-layer guardrail checks for any plan |
| 4. Plan-Agnostic UI | `index.html`, `styles.css`, `app.js`, `plans/registry.js` | Minimal dropdown cheat sheet + printable view |

## Run Locally or Refresh Monthly
- **Open directly:** Double-click `index.html` (no server required) or run `python3 -m http.server 8765`.
- **Refresh Medi-Cal Rx monthly:** Download the latest `Medi-Cal_Rx_Approved_NDC_List.xlsx` from [medi-calrx.dhcs.ca.gov](https://medi-calrx.dhcs.ca.gov/home/cdl/) into `data/raw/`, then run:
  ```bash
  python3 adapters/medi_cal_rx.py && python3 tests/verify_plan.py medi_cal_rx
  ```
- **Adding new plans / add-ons:** Future plans (e.g., Washington Apple Health PDL, Medicare Part D) plug in via a new file in `adapters/` + `plans/registry.js` without modifying `app.js` or existing plans.

*Disclaimer: Clinical decision-support reference built from public California DHCS Medi-Cal Rx files (Dec 2026). The Medi-Cal Rx claims system is the final system of record; no patient PHI is stored or transmitted.*
