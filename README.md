# Ambulatory Care Formulary Quick-Check (California Medi-Cal Rx)

> **Try It Now (1 Click — No Install, No Login):** **[Open Live Web App](https://finchtuna.github.io/formulary-checker/)**

[![Preview of Ambulatory Care Formulary Quick-Check](preview.svg)](https://finchtuna.github.io/formulary-checker/)

## Problem & Clinical Context
In outpatient clinics, patients frequently leave the pharmacy empty-handed when a prescription triggers an avoidable **Prior Authorization (PA)**—extra insurance paperwork—or fails a plan's brand-only rule (for example, California Medi-Cal Rx pays for brand *Symbicort* without a PA, while generic *Breyna* gets rejected). This tool turns the official 42,365-row California DHCS Medi-Cal Rx Approved Drug List into a simple dropdown cheat sheet across four common chronic conditions (**Type 2 Diabetes**, **Hypertension**, **Hyperlipidemia**, and **Asthma**) plus a full 2,776-drug lookup.

## Try It in 30 Seconds (No Coding Needed)
1. Click **[Open Live Web App](https://finchtuna.github.io/formulary-checker/)**.
2. Pick **Asthma** in the *Disease State* dropdown and notice the color badges: **Green (No PA)**, **Amber (No PA if you prescribe the preferred brand)**, and **Red (PA Required)**.
3. Click any medication row (like *Budesonide / Formoterol*) to see the exact Medi-Cal Rx rule and copyable 11-digit drug codes (NDCs), or click **Print Cheat Sheet** for a 1-page clinic handout.

## Guardrails & Flow
Instead of letting an AI guess whether a medication is covered, every badge is computed deterministically from official California DHCS files and checked by a 3-layer automated verification gate (`tests/verify_plan.py`):

```text
Official DHCS Approved Drug List (42,365 NDCs) + Contract Drugs List Rules
        │
        ▼
  catalog/diseases.json        ← Shared chronic-care drug list & route filters
        │
        ▼
  adapters/medi_cal_rx.py      ← Isolated plan adapter (easy to plug in new insurance plans)
        │
        ▼
  tests/verify_plan.py         ← 3-layer guardrail gate (must pass before publishing)
        │
        ▼
  index.html / app.js          ← Simple static web app (works offline or on GitHub Pages)
```

- **Layer 1 — Schema & Completeness:** Verifies all 145 curated drugs match the catalog 1:1 with valid PA statuses, non-empty guidance, and valid NDC formatting.
- **Layer 2 — Clinical Safety & Route-Leak Guard:** Prevents accidental mix-ups across drug forms (e.g., blocks nasal sprays like *QNASL* from showing up as Asthma inhalers, blocks weight-loss *Wegovy* from Type 2 Diabetes, and separates inhaled *Afrezza* from injectable regular insulin).
- **Layer 3 — Real-World Spot Checks:** Confirms 14 well-known Medi-Cal Rx prescribing traps (*Symbicort* vs. *Breyna*, *Airsupra*, *Trelegy*, *Repatha* vs. *Praluent*, *Exforge HCT* vs. *Tribenzor*, *Mounjaro*, *Glumetza*) and checks JS syntax.

## Inspect Before & After (`/sample_data`)
See the exact raw data going in and the clean output coming out in two clicks:
- **Raw Insurance File Excerpt:** [`sample_data/01_input_dhcs_excerpt.csv`](sample_data/01_input_dhcs_excerpt.csv)
- **Cleaned Structured Output:** [`sample_data/02_output_structured_formulary.json`](sample_data/02_output_structured_formulary.json)
- **Automated Safety Check Log:** [`sample_data/03_output_guardrail_verification.txt`](sample_data/03_output_guardrail_verification.txt)

## Run Locally or Refresh Monthly
- **Open directly:** Double-click `index.html` in any browser (no server or install required).
- **Refresh Medi-Cal Rx monthly:** Drop the latest DHCS Excel file into `data/raw/` and run:
  ```bash
  python3 adapters/medi_cal_rx.py && python3 tests/verify_plan.py medi_cal_rx
  ```

*Disclaimer: Clinical reference built from public California DHCS Medi-Cal Rx files (Dec 2026). The Medi-Cal Rx claims system is the final system of record; no patient information is collected or stored.*
