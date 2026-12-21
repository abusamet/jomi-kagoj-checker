import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from jomi_kagoj_checker.core import (  # noqa: E402
    check_batch, check_case, names_match, normalize_name, read_csv_records,
    render_text, summarize,
)

TODAY = date(2026, 12, 21)
FULL = {
    "case_id": "ok-1", "property_type": "plot",
    "seller_name": "Md. Example Rahman", "deed_seller_name": "Mohammad Example Rahman",
    "khatian_owner_name": "Md. Example Rahman", "mutation_name": "Md. Example Rahman",
    "dag_no": "10", "schedule_dag_no": "10", "road_no_main": "2", "road_no_schedule": "2",
    "area_katha": 5, "area_decimal": 8.26, "deed_area_decimal": 8.26,
    "price_per_katha": 400000, "total_price": 2000000, "booking_amount": 100000,
    "chain_start_year": 1998, "dakhila_year": 2026,
    "original_deed": True, "baya_deed_chain": True, "latest_khatian": True,
    "mutation_parcha": True, "dcr": True, "dakhila": True, "mouza_map": True,
    "encumbrance_search": True, "possession_verified": True, "boundary_verified": True,
    "litigation_checked": True, "khas_vested_checked": True, "seller_nid_seen": True,
}


def codes(report):
    return {f.code for f in report.findings}


def test_full_case_ready():
    r = check_case(dict(FULL), today=TODAY)
    assert r.score == 100 and r.grade == "A" and r.verdict == "ready_for_lawyer_review"
    assert r.findings == [] and r.missing_documents == []


def test_name_aliases():
    assert normalize_name("Md. Example Rahman") == "mohammad example rahman"
    assert names_match("Mst. Example Begum", "Most. Example Begum") is True
    assert names_match("Md. A Rahman", "Md. B Karim") is False
    assert names_match("", "Md. A Rahman") is None


def test_name_mismatch_critical():
    r = check_case({**FULL, "khatian_owner_name": "Someone Else"}, today=TODAY)
    assert "name_mismatch_khatian_owner_name" in codes(r)
    assert r.verdict != "ready_for_lawyer_review"


def test_road_and_dag_mismatch():
    r = check_case({**FULL, "road_no_schedule": "3", "schedule_dag_no": "11"}, today=TODAY)
    assert {"road_mismatch", "dag_mismatch"} <= codes(r)


def test_missing_critical_document():
    r = check_case({**FULL, "latest_khatian": False}, today=TODAY)
    assert "missing_latest_khatian" in codes(r)
    assert any(m["field"] == "latest_khatian" and m["critical"] for m in r.missing_documents)
    assert r.score < 100


def test_area_conversion_warning():
    r = check_case({**FULL, "area_decimal": 10, "deed_area_decimal": 10}, today=TODAY)
    assert "area_conversion" in codes(r)


def test_deed_area_mismatch():
    r = check_case({**FULL, "deed_area_decimal": 6.0}, today=TODAY)
    assert "deed_area_mismatch" in codes(r)


def test_price_maths():
    r = check_case({**FULL, "total_price": 2500000}, today=TODAY)
    assert "price_maths" in codes(r)


def test_booking_over_total():
    r = check_case({**FULL, "booking_amount": 3000000}, today=TODAY)
    assert "booking_over_total" in codes(r)


def test_short_chain_and_stale_dakhila():
    r = check_case({**FULL, "chain_start_year": 2020, "dakhila_year": 2020}, today=TODAY)
    assert {"short_chain", "stale_dakhila"} <= codes(r)


def test_approval_without_evidence():
    r = check_case({**FULL, "approval_claimed": "RAJUK approved"}, today=TODAY)
    assert "approval_without_evidence" in codes(r)
    r2 = check_case({**FULL, "approval_claimed": "RAJUK approved",
                     "approval_evidence": "approval letter copy"}, today=TODAY)
    assert "approval_without_evidence" not in codes(r2)


def test_inherited_and_poa_rules():
    r = check_case({**FULL, "inherited": True, "sold_via_poa": True}, today=TODAY)
    assert {"missing_heirship", "poa_unregistered"} <= codes(r)
    r2 = check_case({**FULL, "inherited": True, "heirship_certificate": True,
                     "sold_via_poa": True, "poa_registered": True}, today=TODAY)
    assert r2.verdict == "ready_for_lawyer_review"


def test_flat_plan_evidence():
    r = check_case({**FULL, "property_type": "flat"}, today=TODAY)
    assert "flat_plan_evidence" in codes(r)


def test_empty_record_do_not_pay():
    r = check_case({}, today=TODAY)
    assert r.verdict == "do_not_pay_yet" and r.score == 0 and r.grade == "D"
    assert r.questions_en and r.questions_bn


def test_csv_batch_and_summary():
    text = "case_id,original_deed,latest_khatian\nc1,yes,yes\nc2,no,no\n"
    reports = check_batch(read_csv_records(text), today=TODAY)
    s = summarize(reports)
    assert s["cases"] == 2 and s["critical_findings"] > 0


def test_render_bangla():
    out = render_text([check_case({}, today=TODAY)], lang="bn")
    assert "টাকা দেবেন না" in out and "আইনি পরামর্শ নয়" in out


def test_questions_mirror_findings():
    r = check_case({**FULL, "encumbrance_search": False}, today=TODAY)
    assert any("Encumbrance" in q for q in r.questions_en)
    assert any("তল্লাশি" in q for q in r.questions_bn)
