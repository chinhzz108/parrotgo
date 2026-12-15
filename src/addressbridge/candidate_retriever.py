from __future__ import annotations
import csv
from pathlib import Path
from .normalization import matching_key
from .resources_data import DATA_ROOT as ROOT
def rows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def retrieve(old_code:str):
    old=rows(ROOT/"data/processed/hanoi_old_units.csv"); new={r["official_code"]:r for r in rows(ROOT/"data/processed/hanoi_new_units.csv")}
    rel=rows(ROOT/"data/processed/hanoi_legal_crosswalk_verified.csv")
    all_rel=rows(ROOT/"data/processed/hanoi_crosswalk.csv")
    by_pair={(r["old_unit_code"],r["new_unit_code"]):r for r in rel}
    out=[]
    for r in all_rel:
        if r["old_unit_code"]!=old_code or r["new_unit_code"] not in new: continue
        matched=by_pair.get((r["old_unit_code"],r["new_unit_code"]))
        out.append({"current_unit_code":r["new_unit_code"],"current_unit_name":r["new_unit_name"],"relationship_type":r["relationship_type"],"source_provenance":{"source_id":r["source_id"],"legal_document_id":(matched or {}).get("legal_document_id","") or "","clause":(matched or {}).get("clause_number","") or ""},"legal_evidence_status":"LEGAL_RELATION_VERIFIED" if matched else "NEEDS_LEGAL_REVIEW","location_verification_status":"LOCATION_RESOLUTION_UNVERIFIED"})
    unique={x["current_unit_code"]:x for x in out}; return list(unique.values())
def find_old(ward:str|None,district:str|None):
    if not ward:return []
    key=matching_key(ward); ds=matching_key(district) if district else None; found=[]
    for r in rows(ROOT/"data/processed/hanoi_old_units.csv"):
        if matching_key(r["name"])==key or matching_key(r["name"]).endswith(key):
            if ds and ds not in matching_key(r["parent_district_name"]): continue
            found.append(r)
    return found
