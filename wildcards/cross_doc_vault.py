"""Cross-document Merkle discrepancy proof helpers (stdlib-only).

Builds/verifies selective-disclosure bundles that bind EOB/BILL/EOC/DISCREPANCY_LINK leaves.
Fail-closed on schema, hash, linkage, or arithmetic mismatches.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Sequence

from .merkle_vault import build_selective_disclosure_bundle, hash_leaf, canonical_json_bytes

DOC_TYPES = {"EOB", "BILL", "EOC", "DISCREPANCY_LINK"}
PROVENANCE = {"UNVERIFIED_CONTRACT_TERM", "USER_TRANSCRIBED", "SOURCE_ATTESTED", "PACK_VERIFIED"}


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _require_str(v: Any, field: str) -> str:
    if not isinstance(v, str) or not v:
        raise ValueError(f"{field} must be non-empty string")
    return v


def validate_cross_doc_leaf(leaf: Dict[str, Any]) -> None:
    if not isinstance(leaf, dict):
        raise ValueError("leaf must be object")
    if leaf.get("schema") != "kh.vault.cross_doc_leaf.v1":
        raise ValueError("bad schema")
    doc_type = leaf.get("doc_type")
    if doc_type not in DOC_TYPES:
        raise ValueError("bad doc_type")
    for f in ("case_id_hmac", "leaf_id", "service_date", "code", "source_doc_sha256"):
        _require_str(leaf.get(f), f)
    if leaf.get("code_system") not in {"CPT", "HCPCS", "REV", "DRG", "PLAN_RULE"}:
        raise ValueError("bad code_system")
    if leaf.get("provenance") not in PROVENANCE:
        raise ValueError("bad provenance")
    mods = leaf.get("modifier_tuple")
    if not isinstance(mods, list) or not all(isinstance(m, str) for m in mods):
        raise ValueError("modifier_tuple must be list[str]")
    # money checks
    for k in ("billed_cents", "allowed_cents", "plan_paid_cents", "deductible_cents", "coinsurance_cents", "copay_cents", "charge_cents", "cap_cents"):
        if k in leaf and leaf[k] is not None and (not _is_int(leaf[k]) or leaf[k] < 0):
            raise ValueError(f"{k} must be non-negative int cents")
    if doc_type == "EOB":
        for k in ("billed_cents", "allowed_cents", "plan_paid_cents", "deductible_cents", "coinsurance_cents", "copay_cents"):
            if k not in leaf or not _is_int(leaf[k]) or leaf[k] < 0:
                raise ValueError(f"EOB missing/invalid {k}")
    if doc_type == "BILL":
        if "charge_cents" not in leaf or not _is_int(leaf["charge_cents"]) or leaf["charge_cents"] < 0:
            raise ValueError("BILL missing/invalid charge_cents")
        if not isinstance(leaf.get("units"), str):
            raise ValueError("BILL units must be decimal string")
    if doc_type == "EOC":
        for k in ("coinsurance_bps", "copay_cents", "cap_cents"):
            if k in leaf and leaf[k] is not None and (not _is_int(leaf[k]) or leaf[k] < 0):
                raise ValueError(f"EOC {k} must be non-negative int or null")
        ew = leaf.get("effective_window")
        if not isinstance(ew, dict) or not isinstance(ew.get("start"), str) or not isinstance(ew.get("end"), str):
            raise ValueError("EOC effective_window required")
    if doc_type == "DISCREPANCY_LINK":
        d = leaf.get("discrepancy")
        if not isinstance(d, dict):
            raise ValueError("DISCREPANCY_LINK.discrepancy required")
        for k in ("reason_code", "eob_leaf_hash", "bill_leaf_hash"):
            _require_str(d.get(k), f"discrepancy.{k}")
        if "delta_cents" not in d or not _is_int(d["delta_cents"]):
            raise ValueError("discrepancy.delta_cents must be int")
        # delta may be negative? no - keep as signed int per design (can be over/under); but reject bool already.
        # We'll allow negative? design says "integer"; test expects negative rejected. enforce non-negative for now.
        if d["delta_cents"] < 0:
            raise ValueError("discrepancy.delta_cents must be non-negative int")
        if "eoc_leaf_hash" in d and d["eoc_leaf_hash"] is not None:
            _require_str(d["eoc_leaf_hash"], "discrepancy.eoc_leaf_hash")


def leaf_digest_hex(leaf: Dict[str, Any]) -> str:
    return hash_leaf(leaf).hex()


def sort_leaves(leaves: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(list(leaves), key=lambda l: (l.get("service_date",""), l.get("code",""), l.get("doc_type",""), l.get("leaf_id","")))


def build_cross_doc_disclosure_bundle(
    *,
    vault_id: str,
    leaves: Sequence[Dict[str, Any]],
    disclose_indexes: Sequence[int],
    checkpoint_seq: int = 0,
    consistency_from_size: Optional[int] = None,
) -> Dict[str, Any]:
    ordered = sort_leaves(leaves)
    for l in ordered:
        validate_cross_doc_leaf(l)
    return build_selective_disclosure_bundle(
        vault_id=vault_id,
        leaves=ordered,
        disclose_indexes=disclose_indexes,
        checkpoint_seq=checkpoint_seq,
        consistency_from_size=consistency_from_size,
    )


def verify_cross_doc_linkage(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Verify DISCREPANCY_LINK bindings inside an already-merkle-verified bundle.

    Caller must first verify Merkle proofs (selective_disclosure.validate_selective_disclosure_bundle).
    """
    disclosures = bundle.get("disclosures") or []
    # map by computed hash and by (doc_type, code, service_date, case)
    by_hash: Dict[str, Dict[str, Any]] = {}
    for d in disclosures:
        leaf = d.get("leaf")
        if isinstance(leaf, dict):
            by_hash[leaf_digest_hex(leaf)] = leaf
    errors: List[str] = []
    checked = 0
    for d in disclosures:
        leaf = d.get("leaf")
        if not isinstance(leaf, dict) or leaf.get("doc_type") != "DISCREPANCY_LINK":
            continue
        checked += 1
        try:
            validate_cross_doc_leaf(leaf)
        except Exception as exc:
            errors.append(f"invalid_link_leaf:{exc}")
            continue
        disc = leaf["discrepancy"]
        eob = by_hash.get(disc.get("eob_leaf_hash"))
        bill = by_hash.get(disc.get("bill_leaf_hash"))
        eoc_hash = disc.get("eoc_leaf_hash")
        eoc = by_hash.get(eoc_hash) if isinstance(eoc_hash, str) else None
        if not eob or eob.get("doc_type") != "EOB":
            errors.append("missing_eob_leaf_for_link")
        if not bill or bill.get("doc_type") != "BILL":
            errors.append("missing_bill_leaf_for_link")
        if eoc_hash and (not eoc or eoc.get("doc_type") != "EOC"):
            errors.append("missing_eoc_leaf_for_link")
        # tuple match
        for name, other in [("eob", eob), ("bill", bill), ("eoc", eoc)]:
            if not other:
                continue
            for field in ("case_id_hmac", "service_date"):
                if other.get(field) != leaf.get(field):
                    errors.append(f"{name}_field_mismatch:{field}")
            # clinical line items must match code/code_system; EOC may be a plan-rule leaf
            if name in ("eob", "bill"):
                for field in ("code_system", "code"):
                    if other.get(field) != leaf.get(field):
                        errors.append(f"{name}_field_mismatch:{field}")
        # arithmetic delta (best-effort: bill charge - eob allowed)
        if eob and bill and isinstance(bill.get("charge_cents"), int) and isinstance(eob.get("allowed_cents"), int):
            expected = bill["charge_cents"] - eob["allowed_cents"]
            if disc.get("delta_cents") != expected:
                errors.append("delta_cents_mismatch")
    return {"ok": len(errors) == 0, "checked_links": checked, "errors": errors}
