# Automation Workflow — Batch Paper Audit for a Sales/Buyer Team

Goal: screen many plot/flat cases the same way, every time, with an audit
trail a human can re-check.

## Inputs
One CSV row per case (see `examples/batch_cases.csv` for the columns), filled
from the papers actually received — never from the sales brochure alone.

## Steps
1. Collect papers per case; record only what was physically seen.
2. Run the checker in strict mode so risky cases fail the pipeline:
   `jomi-kagoj-checker check cases.csv --json --strict > report.json`
3. Route by verdict:
   - `ready_for_lawyer_review` → send the full file to the lawyer/land office.
   - `fix_first` → send the generated seller questions; re-run after replies.
   - `do_not_pay_yet` → freeze booking/advance until critical items clear.
4. Attach `report.json` to the CRM/lead record so the next person sees the
   same findings, not a summary of a summary.
5. Re-run after every new document arrives; a score only counts with the
   document in hand.

## Guardrails
- Approval claims stay "unverified" until the evidence document is filed.
- The tool checks consistency, not authenticity. Originals still go to a
  lawyer and the land office before registration.
- Keep buyer/seller personal data in your own systems; this tool is offline
  and stores nothing.
