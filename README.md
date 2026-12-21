<p align="center">
  <img src="assets/banner.svg" alt="Jomi Kagoj Checker" width="100%">
</p>

<h1 align="center">Jomi Kagoj Checker</h1>

<p align="center"><strong>Do the plot papers agree with each other — before you pay the booking money?</strong></p>

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT">
  <img src="https://img.shields.io/badge/CI-GitHub%20Actions-green.svg" alt="CI">
  <img src="https://img.shields.io/badge/version-0.1.0-orange.svg" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/python-3.9%2B-blue.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg" alt="PRs Welcome">
</p>

An offline audit tool for Bangladesh plot/flat purchases. You record what the
seller actually handed over — deed, khatian, mutation, dakhila, mouza map,
encumbrance search — and it checks whether those papers **agree with each
other**, which ones are missing, and exactly what to ask the seller next, in
English and Bangla.

## Why This Exists

In Bangladesh land buying, the expensive mistakes are usually visible on
paper before any money moves: the seller's name on the deed does not match
the khatian, the road number in the main text differs from the schedule, the
dag in the schedule is not the dag being sold, the ownership chain shown is
only a few years long, the latest dakhila is years old, or an "approved
layout" is claimed with no approval document in the file. Buyers — especially
first-time and non-resident buyers — are handed a folder and expected to spot
all of this by eye. Existing checklists describe the steps; this tool runs
them as deterministic checks on your actual case record and produces a score,
a verdict, and ready-to-send seller questions.

It does **not** verify anything with a government office and it is **not
legal advice**. The final step is always a lawyer and the land office with
the originals.

## Key Features

- **Document completeness score** — 13 weighted papers (original deed, baya
  deed chain, latest khatian, mutation parcha, DCR, dakhila, mouza map,
  encumbrance/tallashi search, possession, boundary, litigation and
  khas/vested checks, seller NID), each flagged critical or warning.
- **Cross-field mismatch detection** — seller name across deed / khatian /
  mutation (with Md. = Mohammad, Mst. = Most. spelling variants handled),
  dag number, mouza, khatian number, and road number in main text vs schedule.
- **Area and price maths** — katha ↔ decimal conversion (1 katha ≈ 1.6529
  decimal), quoted area vs deed area, per-katha price × katha vs stated
  total, booking amount larger than total price.
- **Risk rules** — ownership chain shorter than 25 years, stale dakhila,
  approval claimed with no evidence document (reported as unverified, never
  repeated as fact), inherited land without heirship certificate, sale via
  unregistered power of attorney, flat without approved-plan evidence.
- **Verdict, not just a score** — `ready_for_lawyer_review`, `fix_first`, or
  `do_not_pay_yet`, with a grade (A–D).
- **Seller questions in EN + বাংলা** — every finding generates the exact
  question to ask, ready to paste into WhatsApp/Messenger.
- **Batch mode** — CSV in, text or JSON out, `--strict` exit code for
  pipelines and CRM automation.
- **Zero dependencies, fully offline** — Python 3.9+ standard library only;
  no accounts, no uploads, no personal data leaves your machine.

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="Architecture" width="100%">
</p>

```text
case record (JSON/CSV) ──► consistency checks ──► score + verdict ──► EN/BN seller questions
        papers seen            names/dag/road/        ready / fix /        ask, re-run,
                               area/price/chain       do-not-pay           then lawyer
```

## Quick Start

No installation or dependencies needed — clone and run:

```bash
git clone https://github.com/abusamet/jomi-kagoj-checker.git
cd jomi-kagoj-checker
PYTHONPATH=src python3 -m jomi_kagoj_checker check examples/sample_case.json
```

Verified output for the bundled fictional sample:

```text
[demo-plot-1] Score 59/100 (grade C) — DO NOT PAY YET — critical gaps or mismatches
  - (warning) Missing: DCR (duplicate carbon receipt).
  - (critical) Missing: Encumbrance / tallashi search result.
  - (warning) Missing: Boundary matched with mouza map.
  - (warning) Missing: Court case / injunction check done.
  - (warning) Missing: Khas/vested/acquisition status checked.
  - (critical) road number mismatch: '01' vs '03'.
  - (warning) Ownership chain shown covers only 11 years; a 25-year chain is the usual check.
  - (warning) Latest dakhila is from 2024; tax arrears stay with the land.
  - (critical) Approval claimed ('layout approved') with no evidence document recorded. Treat the claim as unverified.
  Ask the seller:
    ...
```

More modes:

```bash
# Bangla report
PYTHONPATH=src python3 -m jomi_kagoj_checker check examples/sample_case.json --lang bn

# Batch CSV with JSON output (for CRM / automation)
PYTHONPATH=src python3 -m jomi_kagoj_checker check examples/batch_cases.csv --json

# Fail a pipeline when any case is do_not_pay_yet (exit code 2)
PYTHONPATH=src python3 -m jomi_kagoj_checker check examples/batch_cases.csv --strict
```

Or use it as a library:

```python
from jomi_kagoj_checker import check_case

report = check_case({
    "case_id": "my-plot",
    "seller_name": "Md. Example Rahman",
    "khatian_owner_name": "Someone Else",
    "original_deed": True,
    "latest_khatian": True,
})
print(report.verdict, report.score)
print(report.questions_en)
```

### Input fields

One JSON object (or CSV row) per case. Record only what you have actually
seen. Key fields: `case_id`, `property_type` (`plot`/`flat`/`land`),
`seller_name`, `deed_seller_name`, `khatian_owner_name`, `mutation_name`,
`dag_no`, `schedule_dag_no`, `mouza`, `schedule_mouza`, `khatian_no`,
`schedule_khatian_no`, `road_no_main`, `road_no_schedule`, `area_katha`,
`area_decimal`, `deed_area_decimal`, `price_per_katha`, `total_price`,
`booking_amount`, `chain_start_year`, `dakhila_year`, `approval_claimed`,
`approval_evidence`, `inherited`, `heirship_certificate`, `sold_via_poa`,
`poa_registered`, `plan_approval_evidence`, plus a boolean per document
(`original_deed`, `baya_deed_chain`, `latest_khatian`, `mutation_parcha`,
`dcr`, `dakhila`, `mouza_map`, `encumbrance_search`, `possession_verified`,
`boundary_verified`, `litigation_checked`, `khas_vested_checked`,
`seller_nid_seen`). See `examples/sample_case.json` and
`examples/batch_cases.csv`.

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — a ready-to-use
  system prompt for an AI assistant that walks a buyer through the papers
  one document at a time, never repeats an approval claim without evidence,
  and ends with verdict + seller questions + next physical step.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — batch
  screening workflow for a buyer/sales team: CSV in, strict-mode gate,
  verdict-based routing, report attached to the CRM record.

## Honest Limitations

- Consistency is not authenticity: a forged paper can agree with another
  forged paper. Originals must still be checked at the sub-registry / land
  office and by a lawyer before registration.
- Name matching handles common spelling variants only; a "match" is not
  proof of identity, and a mismatch needs a human explanation, not panic.
- The 25-year chain and current-year dakhila are widely used due-diligence
  conventions, not guarantees; your lawyer may require more.
- No government database is queried; nothing here confirms ownership,
  approval status, or that a plot is free of disputes.

## Roadmap

- Banglish question variants alongside EN/BN.
- Flat-specific pack: developer agreement, RAJUK plan evidence fields,
  handover/registration cost checklist (evidence-based, never assumed).
- Optional PDF one-page buyer report.
- More name-variant coverage from real (anonymised) mismatch patterns.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Sample data must stay obviously
fictional — never commit real deeds, NIDs, or document numbers.

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
