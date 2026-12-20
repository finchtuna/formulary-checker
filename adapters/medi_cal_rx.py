#!/usr/bin/env python3
"""Medi-Cal Rx Plan Adapter: combines shared catalog + DHCS Approved NDC List + Medi-Cal Rx rules."""

import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG_PATH = os.path.join(ROOT, "catalog", "diseases.json")
RULES_PATH = os.path.join(ROOT, "plans", "medi_cal_rx_rules.json")
XLSX_PATH = os.path.join(ROOT, "data", "raw", "Medi-Cal_Rx_Approved_NDC_List.xlsx")
OUT_DIR = os.path.join(ROOT, "plans", "generated")
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def fmt_ndc(raw: str) -> str:
    d = re.sub(r"\D", "", raw).zfill(11)
    return f"{d[:5]}-{d[5:9]}-{d[9:]}" if len(d) == 11 else raw


def load_dhcs_xlsx(path: str):
    with zipfile.ZipFile(path) as z:
        core = z.read("docProps/core.xml").decode("utf-8", errors="ignore")
        m = re.search(r"<dcterms:modified[^>]*>([^<]+)</dcterms:modified>", core)
        modified = m.group(1)[:10] if m else "unknown"
        ss = ["".join(si.itertext()) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("s:si", NS)]
        rows = ET.fromstring(z.read("xl/worksheets/sheet2.xml")).findall(".//s:sheetData/s:row", NS)

    by_generic = defaultdict(list)
    total = 0
    for r in rows[3:]:
        vals = [
            "" if (v := c.find("s:v", NS)) is None else (ss[int(v.text)] if c.attrib.get("t") == "s" else v.text)
            for c in r.findall("s:c", NS)
        ]
        if len(vals) < 8 or not vals[2].strip():
            continue
        total += 1
        by_generic[vals[2].strip().upper()].append(
            {
                "ndc": fmt_ndc(vals[0].strip()),
                "label": vals[1].strip(),
                "pa": vals[3].strip(),
                "ext": vals[4].strip(),
                "tier": vals[5].strip(),
            }
        )
    return by_generic, total, modified


def classify_status(no_pa: int, pa: int, has_rule: bool) -> str:
    if no_pa == 0:
        return "pa_required"
    if has_rule or (pa > 0 and (pa / (no_pa + pa)) >= 0.25):
        return "code1_or_brand"
    return "no_pa"


def dedup_ndcs(items, limit=35):
    ordered = sorted(items, key=lambda x: (0 if x["pa"] == "No" else 1, x["label"], x["ndc"]))
    out, seen = [], set()
    for x in ordered:
        key = (x["label"], x["pa"])
        if key not in seen:
            seen.add(key)
            out.append(x)
        if len(out) >= limit:
            break
    return out


def build_all_generics(by_generic):
    records = []
    for gen in sorted(by_generic):
        items = by_generic[gen]
        no_pa = [x for x in items if x["pa"] == "No"]
        yes_pa = [x for x in items if x["pa"] == "Yes"]
        st = (
            "no_pa" if no_pa and not yes_pa
            else "mixed" if no_pa and yes_pa
            else "pa_required" if yes_pa
            else "compound_only"
        )
        cov = list(dict.fromkeys(x["label"] for x in no_pa))[:4]
        req = list(dict.fromkeys(x["label"] for x in yes_pa))[:3]
        records.append({"g": gen, "st": st, "n": len(items), "noPa": len(no_pa), "pa": len(yes_pa), "cov": cov, "req": req})
    return records


def build():
    catalog = json.load(open(CATALOG_PATH, encoding="utf-8"))
    rules = json.load(open(RULES_PATH, encoding="utf-8"))
    by_generic, total_ndcs, modified = load_dhcs_xlsx(XLSX_PATH)

    drug_rules = rules["drugRules"]
    disease_notes = rules["diseaseNotes"]
    diseases_out = []

    for d in catalog["diseases"]:
        counts = {"no_pa": 0, "code1_or_brand": 0, "pa_required": 0}
        drugs_out = []
        for spec in d["drugs"]:
            matched = [x for g in spec["generics"] for x in by_generic.get(g, [])]
            if spec.get("include"):
                matched = [x for x in matched if re.search(spec["include"], x["label"], re.I)]
            if spec.get("exclude"):
                matched = [x for x in matched if not re.search(spec["exclude"], x["label"], re.I)]

            rule = drug_rules.get(spec["id"], {})
            no_pa_cnt = sum(1 for x in matched if x["pa"] == "No")
            pa_cnt = sum(1 for x in matched if x["pa"] == "Yes")
            um = rule.get("um", [])
            code_i = rule.get("codeI", "")
            status = classify_status(no_pa_cnt, pa_cnt, bool(um or code_i))
            counts[status] += 1

            drugs_out.append(
                {
                    "id": spec["id"],
                    "name": spec["name"],
                    "brands": spec["brands"],
                    "drugClass": spec["drugClass"],
                    "generics": spec["generics"],
                    "status": status,
                    "um": um,
                    "codeI": code_i,
                    "tip": rule.get("tip", ""),
                    "totalNdcs": len(matched),
                    "noPaNdcs": no_pa_cnt,
                    "paNdcs": pa_cnt,
                    "extendedDuration": any(x["ext"] == "Yes" for x in matched),
                    "tiers": sorted({x["tier"] for x in matched if x["tier"]}),
                    "ndcs": dedup_ndcs(matched),
                }
            )

        notes = disease_notes.get(d["id"], {})
        diseases_out.append(
            {
                "id": d["id"],
                "name": d["name"],
                "shortName": d["shortName"],
                "classes": d["classes"],
                "clinicalPearl": notes.get("clinicalPearl", ""),
                "policyAlert": notes.get("policyAlert", ""),
                "counts": counts,
                "drugs": drugs_out,
            }
        )

    plan_meta = dict(rules["plan"])
    plan_meta.update(
        {
            "ndcListModified": modified,
            "totalApprovedNdcs": total_ndcs,
            "totalUniqueGenerics": len(by_generic),
        }
    )
    payload = {"meta": plan_meta, "diseases": diseases_out}
    all_gen = build_all_generics(by_generic)

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "medi_cal_rx.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    with open(os.path.join(OUT_DIR, "medi_cal_rx.js"), "w", encoding="utf-8") as f:
        f.write("window.PLANS = window.PLANS || {};\nwindow.PLANS['medi-cal-rx'] = ")
        json.dump(payload, f, separators=(",", ":"))
        f.write(";\n")
    with open(os.path.join(OUT_DIR, "medi_cal_rx_all_generics.js"), "w", encoding="utf-8") as f:
        f.write("window.PLAN_ALL_GENERICS = window.PLAN_ALL_GENERICS || {};\nwindow.PLAN_ALL_GENERICS['medi-cal-rx'] = ")
        json.dump(all_gen, f, separators=(",", ":"))
        f.write(";\n")

    print(f"Built Medi-Cal Rx plan: {total_ndcs:,} NDCs, {len(by_generic):,} generics (modified {modified})")
    for d in diseases_out:
        c = d["counts"]
        print(f"  {d['shortName']:16s}: {len(d['drugs']):2d} drugs (No PA: {c['no_pa']:2d} | Brand/Code I: {c['code1_or_brand']:2d} | PA: {c['pa_required']:2d})")


if __name__ == "__main__":
    build()
