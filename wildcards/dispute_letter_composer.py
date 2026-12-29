"""Fail-closed JSONL dispute letter composer gated on vob_term_partition (stdlib-only)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .common import atomic_write_bytes
from .vob_term_partition import partition_vob_terms
from .statutory_window import evaluate_statutory_window


def _format_usd(cents: int) -> str:
    if isinstance(cents, bool) or not isinstance(cents, int):
        raise TypeError("cents must be int")
    sign = "-" if cents < 0 else ""
    mag = abs(cents)
    return f"{sign}${mag // 100}.{mag % 100:02d}"


def load_vob_jsonl(lines: Iterable[str]) -> List[Dict[str, Any]]:
    terms: List[Dict[str, Any]] = []
    for line_no, raw in enumerate(lines, start=1):
        text = raw.strip()
        if not text:
            continue
        obj = json.loads(text)
        if not isinstance(obj, dict):
            raise ValueError(f"Line {line_no} must be a JSON object")
        amt = obj.get("amount_cents")
        if isinstance(amt, bool) or not isinstance(amt, int):
            raise TypeError(f"line_{line_no}.amount_cents must be int cents")
        terms.append({
            "term_id": str(obj.get("term_id", "")),
            "claim_id": str(obj.get("claim_id", "")),
            "status": str(obj.get("status", "")),
            "amount_cents": amt,
            "citation": str(obj.get("citation", "")),
            "description": str(obj.get("description", "")),
        })
    return terms


def _statute_notice_lines(statute_eval: Dict[str, Any]) -> tuple[List[str], List[str]]:
    en: List[str] = []
    es: List[str] = []
    sid = str(statute_eval.get("statute_id") or "")
    dos = str(statute_eval.get("date_of_service") or "")
    deadline = str(statute_eval.get("deadline_date") or statute_eval.get("deadline") or "")
    active = bool(statute_eval.get("active_on_date_of_service"))
    if not active:
        en.append(f"STATUTE_WARNING [INACTIVE_ON_DOS]: {sid} was not active on DOS {dos}.")
        es.append(f"AVISO_LEGAL [INACTIVE_ON_DOS]: {sid} no estaba vigente en la fecha de servicio {dos}.")
    if deadline:
        en.append(f"STATUTE_WINDOW: {sid} deadline {deadline} (anchor {statute_eval.get('anchor_date','')}).")
        es.append(f"PLAZO_LEGAL: plazo de {sid} vence {deadline} (ancla {statute_eval.get('anchor_date','')}).")
    return en, es


def compose_dispute_letter(
    claim_id: str,
    lines: Iterable[str],
    *,
    billed_cents: int = 0,
    strict_raise: bool = False,
    statute_window: Optional[Dict[str, Any]] = None,
    strict_statute_raise: bool = False,
) -> Dict[str, Any]:
    if isinstance(billed_cents, bool) or not isinstance(billed_cents, int):
        raise TypeError("billed_cents must be int")
    raw_lines = list(lines)
    ledger_sha256 = hashlib.sha256(("\n".join(raw_lines) + ("\n" if raw_lines else "")).encode("utf-8")).hexdigest()
    terms = load_vob_jsonl(raw_lines)
    part = partition_vob_terms(terms)
    issues = list(part.get("issues") or [])
    verified = list(part.get("verified") or [])
    unverified = list(part.get("unverified") or [])
    verified_total_cents = sum(int(t.get("amount_cents", 0)) for t in verified)
    unverified_total_cents = sum(int(t.get("amount_cents", 0)) for t in unverified)
    unverified_ids = [str(t.get("term_id")) for t in unverified]
    blocked = bool(unverified) or bool(issues)

    statute_eval = None
    statute_expired = False
    if statute_window:
        statute_eval = evaluate_statutory_window(
            statute_id=str(statute_window.get("statute_id") or ""),
            effective_from=str(statute_window.get("effective_from") or ""),
            effective_to=statute_window.get("effective_to"),
            sol_days=int(statute_window.get("sol_days", 0)),
            date_of_service=str(statute_window.get("date_of_service") or ""),
            anchor_date=statute_window.get("anchor_date"),
        )
        # compute expiration if deadline and evaluation_date provided
        eval_date = statute_window.get("evaluation_date")
        deadline = statute_eval.get("deadline_date")
        if eval_date and deadline:
            statute_expired = str(eval_date) > str(deadline)
            statute_eval["evaluation_date"] = str(eval_date)
            statute_eval["expired"] = statute_expired
        else:
            statute_eval["expired"] = False
        if strict_statute_raise and statute_expired:
            raise ValueError(f"Statute window expired for {statute_eval.get('statute_id')} deadline={deadline}")

    if strict_raise and blocked:
        raise ValueError(f"Blocked final demand: unverified={unverified_ids} issues={issues}")

    billed_str = _format_usd(billed_cents)
    verified_str = _format_usd(verified_total_cents)
    unverified_str = _format_usd(unverified_total_cents)

    if blocked:
        en = [
            f"CLAIM: {claim_id}",
            f"LEDGER_SHA256: {ledger_sha256}",
            "STATUS: BLOCKED_UNVERIFIED_TERMS (FINAL DEMAND TOTAL WITHHELD)",
        ]
        es = [
            f"RECLAMO: {claim_id}",
            f"LEDGER_SHA256: {ledger_sha256}",
            "ESTADO: BLOCKED_UNVERIFIED_TERMS (TOTAL DE DEMANDA FINAL RETENIDO)",
        ]
        if statute_eval:
            st_en, st_es = _statute_notice_lines(statute_eval)
            if statute_expired:
                st_en.insert(0, f"STATUTE_WARNING [EXPIRED_WINDOW]: {statute_eval.get('statute_id')} deadline {statute_eval.get('deadline_date')} (evaluated {statute_eval.get('evaluation_date')}).")
                st_es.insert(0, f"AVISO_LEGAL [EXPIRED_WINDOW]: El plazo de {statute_eval.get('statute_id')} venció {statute_eval.get('deadline_date')} (evaluado {statute_eval.get('evaluation_date')}).")
            en.extend(st_en); es.extend(st_es)
        en += ["", f"Billed Baseline: {billed_str}", f"Verified Floor Subtotal (non-final): {verified_str}", f"Unverified Contract Terms Hold: {unverified_str} across {len(unverified)} item(s)", "", "Blocking Items Requiring Written EOC / SBC Verification:"]
        es += ["", f"Base facturada: {billed_str}", f"Subtotal verificado (no final): {verified_str}", f"Retención por términos no verificados: {unverified_str} en {len(unverified)} elemento(s)", "", "Elementos bloqueantes que requieren verificación escrita de EOC / SBC:"]
        for t in unverified:
            amt = _format_usd(int(t.get("amount_cents", 0)))
            tid = str(t.get("term_id", ""))
            desc = str(t.get("description") or "")
            en.append(f"  - [{tid}] {amt} — {desc or 'No description provided'}")
            es.append(f"  - [{tid}] {amt} — {desc or 'Sin descripción proporcionada'}")
        for issue in issues:
            en.append(f"  - ISSUE {issue.get('code')}: {issue}")
            es.append(f"  - ISSUE {issue.get('code')}: {issue}")
        letter_en = "\n".join(en) + "\n"
        letter_es = "\n".join(es) + "\n"
        final_demand_cents = None
    else:
        final_demand_cents = billed_cents - verified_total_cents
        demand_str = _format_usd(final_demand_cents)
        en = [
            f"CLAIM: {claim_id}",
            f"LEDGER_SHA256: {ledger_sha256}",
            "STATUS: READY_FOR_DISPUTE",
            f"Claim {claim_id}: billed {billed_str}, allowed {verified_str}, delta {demand_str}.",
        ]
        es = [
            f"RECLAMO: {claim_id}",
            f"LEDGER_SHA256: {ledger_sha256}",
            "ESTADO: READY_FOR_DISPUTE",
            f"Reclamo {claim_id}: facturado {billed_str}, permitido {verified_str}, diferencia {demand_str}.",
        ]
        if statute_eval:
            st_en, st_es = _statute_notice_lines(statute_eval)
            if statute_expired:
                st_en.insert(0, f"STATUTE_WARNING [EXPIRED_WINDOW]: {statute_eval.get('statute_id')} deadline {statute_eval.get('deadline_date')} (evaluated {statute_eval.get('evaluation_date')}).")
                st_es.insert(0, f"AVISO_LEGAL [EXPIRED_WINDOW]: El plazo de {statute_eval.get('statute_id')} venció {statute_eval.get('deadline_date')} (evaluado {statute_eval.get('evaluation_date')}).")
            en.extend(st_en); es.extend(st_es)
        en += ["", f"Billed Baseline: {billed_str}", f"Verified Credits / Statutory Floors: {verified_str}", f"Final Demand Total: {demand_str}", "", "Verified Authorities:"]
        es += ["", f"Base facturada: {billed_str}", f"Créditos verificados / topes legales: {verified_str}", f"Total de demanda final: {demand_str}", "", "Autoridades verificadas:"]
        for t in verified:
            amt = _format_usd(int(t.get("amount_cents", 0)))
            en.append(f"  - [{t.get('term_id','')}] {amt} ({t.get('citation','')}) — {t.get('description') or 'Verified adjustment'}")
            es.append(f"  - [{t.get('term_id','')}] {amt} ({t.get('citation','')}) — {t.get('description') or 'Ajuste verificado'}")
        letter_en = "\n".join(en) + "\n"
        letter_es = "\n".join(es) + "\n"

    if blocked:
        pass
    letter_text = f"=== ENGLISH / INGLES ===\n{letter_en}\n=== SPANISH / ESPANOL ===\n{letter_es}"

    next_steps_en = []
    next_steps_es = []
    if blocked:
        next_steps_en.append("Do not send a final demand yet; resolve unverified terms/citations first.")
        next_steps_es.append("No envíe una demanda final todavía; resuelva primero los términos/citas no verificados.")
    if unverified_ids:
        next_steps_en.append("Request written EOC/SBC/plan documents for: " + ", ".join(unverified_ids) + ".")
        next_steps_es.append("Solicite por escrito EOC/SBC/documentos del plan para: " + ", ".join(unverified_ids) + ".")
    if statute_expired:
        next_steps_en.append("Deadline window may be expired; verify dates before filing.")
        next_steps_es.append("El plazo puede haber vencido; verifique las fechas antes de presentar.")
    if not next_steps_en:
        next_steps_en.append("Review verified totals/citations and export the packet.")
        next_steps_es.append("Revise totales/citas verificadas y exporte el paquete.")
    receipt = {
        "claim_id": claim_id,
        "status": "BLOCKED_UNVERIFIED_TERMS" if blocked else "READY_FOR_DISPUTE",
        "locales": ["en", "es"],
        "ledger_sha256": ledger_sha256,
        "billed_cents": billed_cents,
        "verified_total_cents": verified_total_cents,
        "unverified_total_cents": unverified_total_cents,
        "final_demand_cents": final_demand_cents,
        "unverified_term_ids": unverified_ids,
        "blocked": blocked,
        "issue_count": len(issues),
        "statute_eval": statute_eval,
        "next_steps_en": next_steps_en,
        "next_steps_es": next_steps_es,
    }
    return {
        "claim_id": claim_id,
        "status": receipt["status"],
        "blocked": blocked,
        "ledger_sha256": ledger_sha256,
        "verified_total_cents": verified_total_cents,
        "unverified_total_cents": unverified_total_cents,
        "final_demand_cents": final_demand_cents,
        "unverified_term_ids": unverified_ids,
        "issues": issues,
        "statute_eval": statute_eval,
        "bilingual_sections": {"en": letter_en, "es": letter_es},
        "letter_text_en": letter_en,
        "letter_text_es": letter_es,
        "letter_text": letter_text,
        "next_steps_en": next_steps_en,
        "next_steps_es": next_steps_es,
        "receipt": receipt,
    }


def compose_from_jsonl(ledger_path: Path, output_letter_path: Path, *, claim_id: str, billed_cents: int = 0, strict_raise: bool = False, statute_window: Optional[Dict[str, Any]] = None, strict_statute_raise: bool = False, output_receipt_path: Path | None = None) -> Dict[str, Any]:
    with Path(ledger_path).open("r", encoding="utf-8") as fh:
        result = compose_dispute_letter(claim_id, fh, billed_cents=billed_cents, strict_raise=strict_raise, statute_window=statute_window, strict_statute_raise=strict_statute_raise)
    atomic_write_bytes(Path(output_letter_path), result["letter_text"].encode("utf-8"), mode=0o600)
    if output_receipt_path is not None:
        receipt_line = json.dumps(result["receipt"], sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        atomic_write_bytes(Path(output_receipt_path), receipt_line.encode("utf-8"), mode=0o600)
    return result
