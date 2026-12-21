# SPDX-License-Identifier: MIT
"""Offline consistency audit for Bangladesh plot/flat purchase documents.

This tool never verifies documents against any government record and is not
legal advice. It checks whether the papers a seller handed over agree with
each other, which papers are missing, and what to ask before paying.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Iterable

KATHA_TO_DECIMAL = 720.0 / 435.6  # 1 katha = 720 sq ft; 1 decimal = 435.6 sq ft

# (field, weight, critical, label_en, label_bn)
DOCUMENTS: tuple[tuple[str, int, bool, str, str], ...] = (
    ("original_deed", 14, True, "Original registered deed (dolil)", "মূল রেজিস্টার্ড দলিল"),
    ("baya_deed_chain", 10, True, "Chain of prior deeds (baya dolil)", "বায়া দলিলের ধারাবাহিকতা"),
    ("latest_khatian", 12, True, "Latest khatian / porcha", "সর্বশেষ খতিয়ান/পর্চা"),
    ("mutation_parcha", 10, True, "Mutation (namjari) parcha in seller name", "বিক্রেতার নামে নামজারি পর্চা"),
    ("dcr", 4, False, "DCR (duplicate carbon receipt)", "ডিসিআর"),
    ("dakhila", 8, True, "Latest land-tax receipt (dakhila)", "সর্বশেষ খাজনার দাখিলা"),
    ("mouza_map", 6, False, "Mouza map showing the dag", "দাগসহ মৌজা ম্যাপ"),
    ("encumbrance_search", 8, True, "Encumbrance / tallashi search result", "তল্লাশি/দায়মুক্তির সার্চ রিপোর্ট"),
    ("possession_verified", 6, False, "Possession verified on the ground", "মাঠে দখল যাচাই"),
    ("boundary_verified", 6, False, "Boundary matched with mouza map", "মৌজা ম্যাপের সাথে সীমানা মিলানো"),
    ("litigation_checked", 6, False, "Court case / injunction check done", "মামলা/নিষেধাজ্ঞা যাচাই"),
    ("khas_vested_checked", 5, False, "Khas/vested/acquisition status checked", "খাস/অর্পিত/অধিগ্রহণ যাচাই"),
    ("seller_nid_seen", 5, False, "Seller NID seen and name matched", "বিক্রেতার এনআইডি দেখা ও নাম মিলানো"),
)

_NAME_ALIASES = {
    "md": "mohammad", "mohd": "mohammad", "muhammad": "mohammad", "mohammed": "mohammad",
    "mst": "most", "mosammat": "most", "ms": "most",
    "haji": "", "alhaj": "", "late": "", "marhum": "",
}


def normalize_name(name: str | None) -> str:
    if not name:
        return ""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    tokens = re.findall(r"[a-z]+", text.lower())
    out = [_NAME_ALIASES.get(t, t) for t in tokens]
    return " ".join(t for t in out if t)


def names_match(a: str | None, b: str | None) -> bool | None:
    """None when either side is missing (cannot judge)."""
    na, nb = normalize_name(a), normalize_name(b)
    if not na or not nb:
        return None
    if na == nb:
        return True
    sa, sb = set(na.split()), set(nb.split())
    # Same surname + one shared given token is treated as a variant, not proof.
    return len(sa & sb) >= 2 and len(sa ^ sb) <= 1


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(str(value).replace(",", "").replace("Tk", "").strip())
    except ValueError:
        return None


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "ha", "হ্যাঁ", "present", "seen"}


@dataclass
class Finding:
    code: str
    severity: str  # critical | warning | info
    message_en: str
    message_bn: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "severity": self.severity,
                "message_en": self.message_en, "message_bn": self.message_bn}


@dataclass
class CaseReport:
    case_id: str
    score: int
    grade: str
    verdict: str
    findings: list[Finding] = field(default_factory=list)
    missing_documents: list[dict[str, Any]] = field(default_factory=list)
    questions_en: list[str] = field(default_factory=list)
    questions_bn: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id, "score": self.score, "grade": self.grade,
            "verdict": self.verdict,
            "findings": [f.to_dict() for f in self.findings],
            "missing_documents": self.missing_documents,
            "questions_en": self.questions_en, "questions_bn": self.questions_bn,
        }


def check_case(record: dict[str, Any], today: date | None = None) -> CaseReport:
    today = today or date.today()
    case_id = str(record.get("case_id") or "case-1")
    findings: list[Finding] = []
    questions_en: list[str] = []
    questions_bn: list[str] = []

    def add(code: str, sev: str, en: str, bn: str, q_en: str = "", q_bn: str = "") -> None:
        findings.append(Finding(code, sev, en, bn))
        if q_en:
            questions_en.append(q_en)
        if q_bn:
            questions_bn.append(q_bn)

    # --- document completeness -------------------------------------------
    total_weight = sum(w for _, w, *_ in DOCUMENTS)
    earned = 0
    missing: list[dict[str, Any]] = []
    for fname, weight, critical, label_en, label_bn in DOCUMENTS:
        present = _truthy(record.get(fname))
        if fname == "dakhila" and record.get("dakhila_year"):
            present = True
        if present:
            earned += weight
        else:
            missing.append({"field": fname, "critical": critical,
                            "label_en": label_en, "label_bn": label_bn})
            add(f"missing_{fname}", "critical" if critical else "warning",
                f"Missing: {label_en}.", f"নেই: {label_bn}।",
                f"Please share: {label_en}.", f"অনুগ্রহ করে দিন: {label_bn}।")

    # conditional documents
    if _truthy(record.get("inherited")) and not _truthy(record.get("heirship_certificate")):
        add("missing_heirship", "critical",
            "Inherited land but no heirship certificate / partition deed shown.",
            "ওয়ারিশি জমি, কিন্তু ওয়ারিশ সনদ/বণ্টননামা দেখানো হয়নি।",
            "Please share the heirship certificate and confirm every heir joins or consents.",
            "ওয়ারিশ সনদ দিন এবং সব ওয়ারিশ সম্মত কিনা নিশ্চিত করুন।")
    if _truthy(record.get("sold_via_poa")) and not _truthy(record.get("poa_registered")):
        add("poa_unregistered", "critical",
            "Sale via power of attorney but no registered POA shown.",
            "পাওয়ার অব অ্যাটর্নির মাধ্যমে বিক্রি, কিন্তু রেজিস্টার্ড POA দেখানো হয়নি।",
            "Please share the registered power of attorney with the owner's photo and NID details.",
            "মালিকের ছবি ও এনআইডিসহ রেজিস্টার্ড পাওয়ার অব অ্যাটর্নি দিন।")
    if str(record.get("property_type", "")).lower() == "flat" and not _truthy(record.get("plan_approval_evidence")):
        add("flat_plan_evidence", "warning",
            "Flat purchase but no approved-plan evidence recorded.",
            "ফ্ল্যাট কেনা, কিন্তু অনুমোদিত নকশার প্রমাণ রেকর্ড করা হয়নি।",
            "Please share the approved plan copy and the landowner-developer agreement.",
            "অনুমোদিত নকশার কপি ও জমির মালিক-ডেভেলপার চুক্তি দিন।")

    # --- name consistency --------------------------------------------------
    seller = record.get("seller_name")
    for field_name, label_en, label_bn in (
        ("deed_seller_name", "deed", "দলিল"),
        ("khatian_owner_name", "khatian", "খতিয়ান"),
        ("mutation_name", "mutation parcha", "নামজারি পর্চা"),
    ):
        match = names_match(seller, record.get(field_name))
        if match is False:
            add(f"name_mismatch_{field_name}", "critical",
                f"Seller name does not match the {label_en} name "
                f"('{seller}' vs '{record.get(field_name)}').",
                f"বিক্রেতার নাম {label_bn}-এর নামের সাথে মেলে না "
                f"('{seller}' বনাম '{record.get(field_name)}')।",
                f"Why does the {label_en} name differ from the seller's name?",
                f"{label_bn}-এর নাম বিক্রেতার নাম থেকে আলাদা কেন?")

    # --- identifier consistency -------------------------------------------
    def mismatch(a_key: str, b_key: str, code: str, label_en: str, label_bn: str) -> None:
        a, b = str(record.get(a_key) or "").strip(), str(record.get(b_key) or "").strip()
        if a and b and a.lower() != b.lower():
            add(code, "critical",
                f"{label_en} mismatch: '{a}' vs '{b}'.",
                f"{label_bn} অমিল: '{a}' বনাম '{b}'।",
                f"Which {label_en} is correct, '{a}' or '{b}'? Please correct the document.",
                f"কোন {label_bn} সঠিক, '{a}' নাকি '{b}'? নথি সংশোধন করুন।")

    mismatch("dag_no", "schedule_dag_no", "dag_mismatch", "dag number", "দাগ নম্বর")
    mismatch("road_no_main", "road_no_schedule", "road_mismatch", "road number", "রোড নম্বর")
    mismatch("mouza", "schedule_mouza", "mouza_mismatch", "mouza", "মৌজা")
    mismatch("khatian_no", "schedule_khatian_no", "khatian_mismatch", "khatian number", "খতিয়ান নম্বর")

    # --- area and price maths ---------------------------------------------
    katha, decimal = _num(record.get("area_katha")), _num(record.get("area_decimal"))
    deed_decimal = _num(record.get("deed_area_decimal"))
    if katha and decimal:
        expected = katha * KATHA_TO_DECIMAL
        if abs(expected - decimal) / expected > 0.02:
            add("area_conversion", "warning",
                f"Area does not convert: {katha:g} katha is about {expected:.2f} decimal, "
                f"not {decimal:g} decimal.",
                f"পরিমাণ মেলে না: {katha:g} কাঠা ≈ {expected:.2f} শতাংশ, {decimal:g} শতাংশ নয়।",
                "Please confirm the exact area in both katha and decimal.",
                "কাঠা ও শতাংশ—দুই হিসাবেই সঠিক পরিমাণ নিশ্চিত করুন।")
    if decimal and deed_decimal and abs(decimal - deed_decimal) / max(decimal, deed_decimal) > 0.01:
        add("deed_area_mismatch", "critical",
            f"Quoted area {decimal:g} decimal differs from deed area {deed_decimal:g} decimal.",
            f"বলা পরিমাণ {decimal:g} শতাংশ, দলিলে {deed_decimal:g} শতাংশ।",
            "Which area will be registered, and at what price?",
            "কোন পরিমাণ রেজিস্ট্রি হবে এবং দাম কত?")
    per_katha, total = _num(record.get("price_per_katha")), _num(record.get("total_price"))
    if per_katha and katha and total:
        expected_total = per_katha * katha
        if abs(expected_total - total) / expected_total > 0.01:
            add("price_maths", "warning",
                f"Price maths off: {per_katha:,.0f} x {katha:g} katha = {expected_total:,.0f}, "
                f"but total is stated as {total:,.0f}.",
                f"দামের হিসাব মেলে না: {per_katha:,.0f} × {katha:g} কাঠা = {expected_total:,.0f}, "
                f"কিন্তু মোট বলা হয়েছে {total:,.0f}।",
                "Please confirm the total price in writing with the per-katha rate.",
                "কাঠাপ্রতি দরসহ মোট দাম লিখিতভাবে নিশ্চিত করুন।")
    booking = _num(record.get("booking_amount"))
    if booking and total and booking > total:
        add("booking_over_total", "critical",
            "Booking amount is larger than the total price.",
            "বুকিংয়ের টাকা মোট দামের চেয়ে বেশি।")

    # --- chain, tax year, approvals ---------------------------------------
    chain_year = _num(record.get("chain_start_year"))
    if chain_year:
        years = today.year - int(chain_year)
        if years < 25:
            add("short_chain", "warning",
                f"Ownership chain shown covers only {years} years; a 25-year chain is the usual check.",
                f"মালিকানার ধারাবাহিকতা মাত্র {years} বছর; সাধারণত ২৫ বছর দেখা হয়।",
                "Please share earlier deeds so the chain covers at least 25 years.",
                "আগের দলিলগুলো দিন যাতে ধারাবাহিকতা অন্তত ২৫ বছর হয়।")
    dakhila_year = _num(record.get("dakhila_year"))
    if dakhila_year and int(dakhila_year) < today.year - 1:
        add("stale_dakhila", "warning",
            f"Latest dakhila is from {int(dakhila_year)}; tax arrears stay with the land.",
            f"সর্বশেষ দাখিলা {int(dakhila_year)} সালের; বকেয়া খাজনা জমির সাথেই থাকে।",
            "Please share the current-year dakhila and confirm no arrears.",
            "চলতি বছরের দাখিলা দিন এবং বকেয়া নেই নিশ্চিত করুন।")

    approval_claimed = str(record.get("approval_claimed") or "").strip()
    approval_evidence = str(record.get("approval_evidence") or "").strip()
    if approval_claimed and not approval_evidence:
        add("approval_without_evidence", "critical",
            f"Approval claimed ('{approval_claimed}') with no evidence document recorded. "
            "Treat the claim as unverified.",
            f"অনুমোদনের দাবি ('{approval_claimed}') আছে, কিন্তু প্রমাণের নথি নেই। "
            "দাবিটি যাচাইহীন ধরে নিন।",
            f"Please share the approval document for: {approval_claimed}.",
            f"এই অনুমোদনের নথি দিন: {approval_claimed}।")

    # --- score / verdict ----------------------------------------------------
    critical_count = sum(1 for f in findings if f.severity == "critical")
    warning_count = sum(1 for f in findings if f.severity == "warning")
    base = round(100 * earned / total_weight) if total_weight else 0
    penalty = 6 * sum(1 for f in findings if f.severity == "critical" and not f.code.startswith("missing_"))
    score = max(0, min(100, base - penalty))
    grade = "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 50 else "D"
    if critical_count == 0 and score >= 85:
        verdict = "ready_for_lawyer_review"
    elif critical_count <= 2 and score >= 50:
        verdict = "fix_first"
    else:
        verdict = "do_not_pay_yet"
    _ = warning_count
    return CaseReport(case_id, score, grade, verdict, findings, missing, questions_en, questions_bn)


def check_batch(records: Iterable[dict[str, Any]], today: date | None = None) -> list[CaseReport]:
    return [check_case(r, today=today) for r in records]


def read_csv_records(text: str) -> list[dict[str, Any]]:
    return [dict(row) for row in csv.DictReader(io.StringIO(text))]


def summarize(reports: list[CaseReport]) -> dict[str, Any]:
    verdicts: dict[str, int] = {}
    for r in reports:
        verdicts[r.verdict] = verdicts.get(r.verdict, 0) + 1
    return {
        "cases": len(reports),
        "verdicts": verdicts,
        "average_score": round(sum(r.score for r in reports) / len(reports), 1) if reports else 0,
        "critical_findings": sum(1 for r in reports for f in r.findings if f.severity == "critical"),
    }


_VERDICT_EN = {
    "ready_for_lawyer_review": "READY FOR LAWYER REVIEW (still not a title guarantee)",
    "fix_first": "FIX FIRST — resolve the items below before paying",
    "do_not_pay_yet": "DO NOT PAY YET — critical gaps or mismatches",
}
_VERDICT_BN = {
    "ready_for_lawyer_review": "আইনজীবীর যাচাইয়ের জন্য প্রস্তুত (তবুও মালিকানার গ্যারান্টি নয়)",
    "fix_first": "আগে ঠিক করুন — টাকা দেওয়ার আগে নিচের বিষয়গুলো মেটান",
    "do_not_pay_yet": "এখনো টাকা দেবেন না — গুরুতর ঘাটতি বা অমিল আছে",
}


def render_text(reports: list[CaseReport], lang: str = "en") -> str:
    bn = lang == "bn"
    lines: list[str] = []
    for r in reports:
        verdict = (_VERDICT_BN if bn else _VERDICT_EN)[r.verdict]
        lines.append(f"[{r.case_id}] {'স্কোর' if bn else 'Score'} {r.score}/100 "
                     f"({'গ্রেড' if bn else 'grade'} {r.grade}) — {verdict}")
        for f in r.findings:
            lines.append(f"  - ({f.severity}) {f.message_bn if bn else f.message_en}")
        questions = r.questions_bn if bn else r.questions_en
        if questions:
            lines.append("  " + ("বিক্রেতাকে জিজ্ঞেস করুন:" if bn else "Ask the seller:"))
            lines.extend(f"    {i}. {q}" for i, q in enumerate(questions, 1))
        lines.append("")
    lines.append("নোট: এটি নথির পারস্পরিক মিল যাচাই মাত্র, আইনি পরামর্শ নয়।"
                 if bn else
                 "Note: this checks document consistency only; it is not legal advice.")
    return "\n".join(lines)
