#!/usr/bin/env python3
"""Reusable 3-layer verification suite for any generated plan in plans/generated/<plan>.json."""

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG_PATH = os.path.join(ROOT, "catalog", "diseases.json")
NDC_RE = re.compile(r"^\d{5}-\d{4}-\d{2}$")
VALID_STATUSES = {"no_pa", "code1_or_brand", "pa_required"}
ASTHMA_BANNED = ("NASAL", "QNASL", "OMNARIS", "CREAM", "OINT", "LOTION", "RECTAL", "DR 3 MG", "EC 3 MG")


def check_schema(plan, catalog):
    errors = []
    meta = plan.get("meta", {})
    for k in ("id", "name", "shortName", "totalApprovedNdcs", "totalUniqueGenerics"):
        if not meta.get(k):
            errors.append(f"Missing meta.{k}")

    cat_by_id = {d["id"]: d for d in catalog["diseases"]}
    plan_by_id = {d["id"]: d for d in plan.get("diseases", [])}
    if set(cat_by_id) != set(plan_by_id):
        errors.append(f"Disease set mismatch: {set(cat_by_id) ^ set(plan_by_id)}")
        return errors

    for did, cd in cat_by_id.items():
        pd = plan_by_id[did]
        cat_drug_ids = [dr["id"] for dr in cd["drugs"]]
        plan_drug_ids = [dr["id"] for dr in pd.get("drugs", [])]
        if cat_drug_ids != plan_drug_ids:
            errors.append(f"[{did}] Drug list mismatch vs catalog")

        tally = {"no_pa": 0, "code1_or_brand": 0, "pa_required": 0}
        for dr in pd.get("drugs", []):
            st = dr.get("status")
            if st not in VALID_STATUSES:
                errors.append(f"[{dr['id']}] Invalid status: {st}")
            else:
                tally[st] += 1
            if dr.get("drugClass") not in cd["classes"]:
                errors.append(f"[{dr['id']}] Unknown drugClass: {dr.get('drugClass')}")
            if not dr.get("tip"):
                errors.append(f"[{dr['id']}] Empty prescriber tip")
            if dr.get("totalNdcs", 0) <= 0 or not dr.get("ndcs"):
                errors.append(f"[{dr['id']}] Zero matched NDCs")
            for n in dr.get("ndcs", []):
                if not NDC_RE.match(n.get("ndc", "")):
                    errors.append(f"[{dr['id']}] Malformed NDC: {n.get('ndc')}")
        if pd.get("counts") != tally:
            errors.append(f"[{did}] Counts mismatch: header={pd.get('counts')} actual={tally}")
    return errors


def check_safety_and_consistency(plan):
    errors = []
    for d in plan.get("diseases", []):
        for dr in d.get("drugs", []):
            st, no_pa, pa = dr["status"], dr["noPaNdcs"], dr["paNdcs"]
            if no_pa == 0 and st != "pa_required":
                errors.append(f"[{dr['id']}] 0 No-PA NDCs but status={st}")
            if st == "pa_required" and no_pa > 0:
                errors.append(f"[{dr['id']}] status=pa_required but noPaNdcs={no_pa}")
            if (dr.get("um") or dr.get("codeI")) and st == "no_pa":
                errors.append(f"[{dr['id']}] Has UM/Code I rules but status=no_pa")

            for n in dr.get("ndcs", []):
                lbl = n["label"].upper()
                if d["id"] == "asthma" and any(w in lbl for w in ASTHMA_BANNED):
                    errors.append(f"[{dr['id']}] Asthma route leak: {n['label']}")
                if dr["id"] == "t2dm-semaglutide-injectable-oral-for-t2dm" and "WEGOVY" in lbl:
                    errors.append(f"[{dr['id']}] Weight-loss Wegovy leaked into T2DM")
                if dr["id"] == "t2dm-tirzepatide-for-t2dm" and "ZEPBOUND" in lbl:
                    errors.append(f"[{dr['id']}] Weight-loss Zepbound leaked into T2DM")
                if dr["id"] == "t2dm-insulin-regular-human-u-100-u-500" and "AFREZZA" in lbl:
                    errors.append(f"[{dr['id']}] Inhaled Afrezza leaked into injectable regular insulin")
    return errors


def check_medi_cal_rx_spot_checks(plan):
    errors = []
    drugs = {dr["id"]: dr for d in plan["diseases"] for dr in d["drugs"]}
    expected = [
        ("asthma-budesonide-formoterol", "code1_or_brand", 2, 8),
        ("asthma-albuterol-budesonide-ics-saba-reliever", "code1_or_brand", 1, 0),
        ("asthma-fluticasone-umeclidinium-vilanterol", "pa_required", 0, 4),
        ("asthma-beclomethasone-dipropionate", "code1_or_brand", 2, 2),
        ("lipids-evolocumab", "code1_or_brand", 6, 0),
        ("lipids-alirocumab", "pa_required", 0, 2),
        ("lipids-icosapent-ethyl", "pa_required", 0, 16),
        ("htn-amlodipine-valsartan-hctz", "pa_required", 0, 20),
        ("htn-olmesartan-amlodipine-hctz", "no_pa", 50, 0),
        ("t2dm-tirzepatide-for-t2dm", "code1_or_brand", 6, 0),
        ("t2dm-dapagliflozin", "no_pa", 52, 0),
        ("t2dm-metformin-er-1-000-mg-gastric-retention", "pa_required", 0, 8),
        ("t2dm-insulin-regular-human-u-100-u-500", "no_pa", 6, 0),
        ("t2dm-insulin-human-inhaled", "pa_required", 0, 6),
    ]
    for did, exp_st, exp_nopa, exp_pa in expected:
        dr = drugs.get(did)
        if not dr:
            errors.append(f"Spot-check missing drug: {did}")
            continue
        if (dr["status"], dr["noPaNdcs"], dr["paNdcs"]) != (exp_st, exp_nopa, exp_pa):
            errors.append(
                f"Spot-check failed for {did}: got ({dr['status']}, {dr['noPaNdcs']}, {dr['paNdcs']}), "
                f"expected ({exp_st}, {exp_nopa}, {exp_pa})"
            )

    # Check JS bundles parse cleanly
    for fname in ("medi_cal_rx.js", "medi_cal_rx_all_generics.js"):
        fpath = os.path.join(ROOT, "plans", "generated", fname)
        res = subprocess.run(["node", "--check", fpath], capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"JS syntax error in {fname}: {res.stderr.strip()}")
    return errors


def verify(plan_slug="medi_cal_rx"):
    plan_path = os.path.join(ROOT, "plans", "generated", f"{plan_slug}.json")
    catalog = json.load(open(CATALOG_PATH, encoding="utf-8"))
    plan = json.load(open(plan_path, encoding="utf-8"))

    e1 = check_schema(plan, catalog)
    e2 = check_safety_and_consistency(plan)
    e3 = check_medi_cal_rx_spot_checks(plan) if plan_slug == "medi_cal_rx" else []

    print(f"=== Verifying plan: {plan_slug} ===")
    print(f"  Layer 1 (Schema & Catalog Integrity):   {'PASS' if not e1 else f'FAIL ({len(e1)})'}")
    print(f"  Layer 2 (Route-Leak & Rule Safety):     {'PASS' if not e2 else f'FAIL ({len(e2)})'}")
    print(f"  Layer 3 (Clinical Spot-Checks & JS):    {'PASS' if not e3 else f'FAIL ({len(e3)})'}")

    all_errors = e1 + e2 + e3
    for err in all_errors[:20]:
        print("   !", err)
    return 0 if not all_errors else 1


if __name__ == "__main__":
    slug = sys.argv[1] if len(sys.argv) > 1 else "medi_cal_rx"
    sys.exit(verify(slug))
