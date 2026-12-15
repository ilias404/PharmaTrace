# PharmaTrace — Full Project Compliance Audit

**Audit date:** 15 December 2026
**Baseline:** repository `main` at `2a105734` (`Initial commit: PharmaTrace Odoo 19 logistics solution`)
**Requirements source:** `PharmaTrace — Brief de projet.md` (local source; intentionally not part of the public repository).

> **Status note (15 December 2026):** The findings below describe the baseline before remediation. See [Post-remediation verification](#post-remediation-verification) for the current result. The original matrix remains as the historical audit record.

## Executive assessment

PharmaTrace is a coherent Odoo 19 Community proof of concept. The addon is installed in the running instance; the main menu entries and ten custom views are active. The Python/XML module loaded successfully in the latest available test run, and its nine Odoo test methods passed. Read-only inspection confirmed the Oujda demo company, warehouse locations, four lot-tracked products, eight lots, alerts, and scheduled jobs. The advisor's repository review also identifies a confirmed packaging blocker: the cron XML is ignored and missing from the pushed Git tree, although the local database has that cron already installed.

**At the baseline commit, the project was not ready to submit as a complete response to the brief.** A fresh GitHub clone could not install the addon because `addons/pharmatrace/data/logistics_cron.xml` was absent from the pushed tree. The required French report, presentation, recording, screenshots, and backup procedure were absent. The E2E test did not generate replenishment or the promised cold-chain alert. The live database had duplicate reorder rules and no recorded transactions. The reasons and evidence are preserved in the historical matrix below.

No application code or database records were changed during the baseline audit. This report preserves those original observations; subsequent remediation is documented below.

## Scope and evidence

- Read the complete original Markdown brief and all tracked project source/configuration files.
- Inspected the running Compose services and Odoo database using read-only Docker/ORM queries. PostgreSQL was healthy; Odoo and the `pharmatrace` module were running/installed.
- Authenticated to the local Odoo web endpoints and verified the PharmaTrace menus and active views. The menu paths below are confirmed from the live Odoo menu records.
- A visual browser session and screenshots could not be captured: the computer-use browser helper failed to initialize (`failed to write kernel assets: The system cannot find the path specified`). The menu/view checks are API-backed, not a claim that every screen was manually clicked through.
- The available Odoo test run on 15 December reported **0 failed, 0 errors of 9 module tests**. `docker compose config --quiet` also passed. The E2E test is an Odoo transaction test; its created orders/receipts are rolled back and are not live demo evidence.
- Reproduced the quarantine findings in a uniquely named transient Odoo transaction and explicitly rolled it back: a 12 °C receipt was blocked with zero on-hand quantity in Quarantine; changing that same line to 5 °C changed the lot to compliant but kept its Quarantine destination; validation then succeeded, and a subsequent sale reserved that lot from Quarantine. No probe records were committed.
- Initial Docker access was denied by the session sandbox. Read-only container checks succeeded after the permitted access request. No Odoo functional error was observed during the successful checks.

### Live database snapshot

| Observation | Result |
|---|---|
| Company and warehouse | Oriental Pharma Distribution; Oujda Central Warehouse (`OPD`) |
| Internal locations | `OPD/Stock`, Ambient Storage, Cold Storage, Quarantine; FEFO is set on `OPD/Stock` and Cold Storage |
| Products and lots | Four seeded storable products, all lot-tracked with expiration enabled; eight lots with the declared opening quantities |
| Reorder rules | Eight active rules: one at `OPD/Stock` and one at a child storage location for each seeded product |
| Current transactions | 0 sale orders, 0 purchase orders, 0 pickings, 0 temperature audit logs |
| KPI history | One snapshot dated 14 December; stockout, service, delivery time, OTIF, and cold-chain values are all 0 |
| Current alerts | Two active medium expiry alerts for the seeded paracetamol and amoxicillin lots |
| Scheduled actions | Alert and KPI crons are active, daily; last call was 14 December and next call was scheduled for 15 December at inspection time |
| PharmaTrace UI records | Root menu, KPI Dashboard, KPI History, Operations, Logistics Alerts, Check for Alerts Now, and Temperature Audit are installed; ten custom views are active |

The zero KPIs reflect that the current database contains seed inventory only, not the transaction scenario. Also, the four cold-chain opening lots are marked `compliant` with a seeded 5 °C and timestamp, but there are no temperature audit records for those claims. Treat those fields as synthetic opening-data assumptions, not evidence of measured receipts.

## Compliance matrix

Statuses use the requested definitions: **PASS** means implemented and successfully tested; **PARTIAL** means incomplete or insufficiently tested; **FAIL** means missing or not functioning; **NOT VERIFIED** means the available evidence cannot establish the behavior.

| Requirement | Expected behavior | Actual implementation | Test performed | Status | Required action |
|---|---|---|---|---|---|
| Address the four business problems | Improve stock visibility, delays, sensitive-product traceability, and logistics performance measurement | Standard Odoo stock and lot flows plus alert, cold-chain, and KPI addon models; no live business transactions currently demonstrate the improvements | Source review and read-only live database inspection; no sales/purchase/transfer records in the database | PARTIAL | Run and capture the full demonstration; use its results to substantiate each business claim |
| Odoo Community and technical stack | Odoo CE with PostgreSQL, Docker, one justified custom module, no Enterprise-only dependency | `docker-compose.yml`; addon manifest depends on `stock`, `purchase`, `sale_management`, `mail`, and `product_expiry`; no Enterprise addon listed | Compose validation; running containers; Odoo module installed | PASS | Keep the architecture statement in the report and explain why the addon is needed beyond standard Odoo |
| Fresh clone installs from the pushed repository | All manifest-listed addon files are present in Git and a clean clone can install the module | `__manifest__.py` loads `data/logistics_cron.xml`, but `.gitignore` contains unanchored `data/`; `git check-ignore` confirms `addons/pharmatrace/data/logistics_cron.xml` is ignored, and `git ls-tree origin/main` confirms it is absent from the remote tree. The local file exists, explaining why the installed database still has its cron | Compared manifest, ignore match, local file, and pushed `origin/main` tree; no fresh install attempted because the missing file already proves the failure | FAIL | Change the rule to root-anchored `/data/` (or narrower), explicitly add the cron XML, push a fix, and install from a clean clone |
| Warehouse and location configuration | Oujda warehouse with ambient, cold, and quarantine zones | `scripts/setup_data.py` creates/updates the warehouse and three internal locations; live records confirm them | Read-only Odoo ORM inspection | PASS | Capture the locations screen for the video/report |
| Products and categories | Ambient medicines and cold-chain medicines with correct handling | `scripts/setup_data.py` seeds four storable products and two categories, lot/expiry configuration, cold-chain flags and thresholds | Source review; live records confirm four products, lot tracking, expiration, and cold-chain limits | PASS | Show one ambient and one refrigerated product in the demonstration |
| Suppliers and customers | Sample suppliers and pharmacies/clinics available for purchasing and sales | `ensure_partner()` seeds three suppliers and three customers, including Clinique Nador Al Jadida | Source review; live customer records found | PASS | Demonstrate the Nador customer and a supplier on their respective documents |
| Purchase/sales/inventory standard flows | Create and validate purchase receipts, sales orders, stock movements, and deliveries using Odoo standard apps | Odoo core models are used; the test creates a PO, validates a compliant receipt, delivers a sales order, and checks lot delivery linkage | `test_demo_purchase_to_customer_lot_traceability`; live database currently has no documents | PARTIAL | Reproduce the flow in the actual Odoo interface and save screenshots/video evidence |
| Lot and expiry traceability | Track each product by lot and expiration; trace supplier-to-customer movement | Products are lot-tracked; seed script assigns expiration dates; test checks the received lot is on the completed customer delivery | Live product/lot read; E2E test assertions around `delivery_count` and `delivery_ids` | PASS | Capture the lot traceability report in Odoo; the API/test evidence is not a screenshot |
| FEFO and putaway | Store ambient/cold products in the correct zones and pick earliest expiry first in the insulin scenario | Putaway rules are seeded for both categories; FEFO is set on stock root and Cold Storage; E2E test explicitly sets FEFO before testing | Runtime location inspection and E2E lot-selection assertion | PARTIAL | Verify FEFO from the saved demo configuration on a fresh database; add an ambient removal strategy if ambient products must also use FEFO |
| Automatic replenishment | Order below the reorder minimum and generate the appropriate replenishment/RFQ | `trigger='auto'` orderpoints are created in `scripts/setup_data.py`; standard Odoo scheduling is relied on. Current DB has eight rules for four products: a parent rule and a child-location rule per product | E2E test checks forecast below minimum but creates POs manually. The advisor reports a separate shell replay generated one 64-unit request; this was not independently reproduced in this audit, and the review's fresh-clone claim conflicts with the missing cron XML. Live DB has no POs | PARTIAL | Reconcile duplicate rules; add a clean-database test proving one correct replenishment request/RFQ is generated |
| Cold-chain product limits | Product-specific min/max limits; reject invalid ranges | `ProductTemplate._check_cold_chain_temperature_range()` and product form tab in `cold_chain.py` / `cold_chain_views.xml` | Module loads; receipt tests exercise 2–8 °C limits | PASS | Keep configuration in the product record and show the limits in the demonstration |
| Temperature, user, timestamp, and audit record | Every cold-chain receipt reading is recorded with product, lot, user, time, and compliance result | `StockMoveLine._register_temperature_reading()` writes line metadata and creates `pharmatrace.temperature.log`; normal users have read-only ACL on the audit model | Compliant/out-of-range audit tests; live database currently has zero audit logs | PARTIAL | Add assertions for recorded user/time and access rights; show a real log in the video |
| Missing/out-of-range readings block receipt | Do not validate cold-chain receipt without a reading or with a reading outside product range | `StockPicking.button_validate()` rejects missing and quarantined lines; out-of-range measurement changes destination to Quarantine and sets lot status | `test_missing_measurement_blocks_receipt`, `test_out_of_range_receipt_is_quarantined_and_blocked`, and E2E test pass | PASS | Preserve these regression tests |
| Physical quarantine behavior | The rejected physical batch is represented in quarantine and cannot fulfil customer demand | The code changes the draft receipt line destination to Quarantine, creates/marks a quarantined lot, then blocks receipt validation. No stock move is posted into Quarantine while blocked | Existing test checks draft line destination/status. Transient rollback probe confirmed 0 quarantine quantity after the blocked 12 °C validation | PARTIAL | Decide whether this is a rejected/returned receipt or a controlled quarantined receipt. Implement and test the actual stock state; do not describe a draft line as on-hand quarantine inventory |
| Quarantined stock cannot be reserved/delivered | No lot in Quarantine may be reserved on an outgoing customer delivery | Quarantine is a child of `OPD/Stock`; standard reservation searches the warehouse stock subtree. A transient probe confirmed an outgoing delivery reserved the test lot from `OPD/Stock/Quarantine` | Transient sale/reservation probe, explicitly rolled back; advisor's review reports the same behavior with 44 units reserved | FAIL | Move Quarantine to a sibling under the warehouse view location and test that reservation excludes it; add an explicit safeguard if needed |
| Corrected temperature after an out-of-range entry | A lot once recorded outside range must not silently become compliant, and the line/lot/location must remain consistent | A 12 °C reading marks the line/lot quarantined and sets destination to Quarantine. Rewriting to 5 °C marks it compliant but keeps the Quarantine destination; validation then succeeds | Transient rollback probe reproduced the mismatch and successful validation; no such test exists in the suite | FAIL | Make non-compliant readings immutable or require an audited supervisor correction flow; keep lot status, destination, and history consistent |
| Automatic cold-chain alert | An out-of-range receipt alerts the responsible person as described in the storyboard | Alert type `cold_chain` exists in the selection, but `_cron_check_logistics_alerts()` only creates low-stock, late-receipt, and expiry alerts; temperature logging does not call `_upsert_alert()` | E2E test does not assert a cold-chain alert/activity; source has no creation path | FAIL | Create and test an assigned cold-chain alert/activity when a non-compliant attempt is recorded |
| Low-stock alerts | Detect forecast under minimum, create an alert and assigned activity, avoid repeated duplicate alerts | `_cron_check_logistics_alerts()` and `_upsert_alert()`; alerts are deduplicated by alert/source/company | `test_alert_cron_creates_one_alert_and_activity_per_source` passes; live DB contains two expiry alerts | PASS | Re-test with the reconciled single orderpoint per product |
| Late-receipt and expiry alerts | Detect overdue incoming transfers and lots within product expiry alert window | Alert cron searches scheduled incoming pickings and lot `alert_date`; assigns user/activity and severity | `test_alert_cron_detects_late_receipt_and_expiring_stock` passes; two live expiry alerts exist | PASS | Capture an alert/activity in the Odoo UI; no overdue live receipt exists now |
| Alert severity and ordering | Severity should reflect risk and high-risk alerts should be prominent | Code assigns medium/high by lateness, on-hand, and days-to-expiry; alert list decorates medium/high. Model sort is string `_order = 'severity desc'`, not an explicit business priority order | Source review; tests do not assert severity order | PARTIAL | Define a numeric/explicit severity rank and assert priority ordering in tests |
| Duplicate-alert prevention and activity assignment | One active alert/activity per source, assigned to the responsible user | `_upsert_alert()` updates an alert by source identity and creates a warning activity; tests confirm one alert/activity after repeated scan | `test_alert_cron_creates_one_alert_and_activity_per_source` passes | PASS | Add test for closing then reopening an alert and for responsible-user assignment |
| Email notifications | Optional email notification if configured | No email sending code or outgoing mail configuration; Odoo activities are used instead | Source and Compose review | PARTIAL | Explicitly present email as unimplemented/out of scope unless the team can configure and test an SMTP server |
| Stockout KPI | Count lines short due to stock / total confirmed storable lines | `_mark_pharmatrace_stockouts()` compares move demand and forecast; daily cron also detects open shortages; target currently 5% while brief proposes `<2%` | `test_sales_confirmation_marks_stockout_for_kpi` passes; target test asserts 5%; E2E scenario asserts its 20-unit order is **not** a stockout | PARTIAL | Align target with the brief or justify it; make the storyboard's stockout claim match the actual order quantities |
| Service-rate KPI | On-time fully served quantities / ordered quantities | `_cron_update_snapshot()` counts the full ordered quantity only when the whole sale line is delivered and its completed pickings meet the deadline | Source review only; no numerical service-rate test. Target 95% matches brief | PARTIAL | Add tests for full, partial, late, and split deliveries; document whether service is all-or-nothing at sale-line level |
| Average delivery-time KPI | Mean elapsed time between order and actual delivery; proposed target ≤24 h | Uses `date_done - date_order` per completed outgoing picking; target is 48 h | Source review; no numerical formula test; test suite asserts current 48 h target | PARTIAL | Align the 24 h target with the brief or justify 48 h and add deterministic date-based tests |
| OTIF KPI | On-time and complete deliveries / total deliveries; target ≥95% | Counts completed outgoing pickings that are full and meet a commitment/deadline/scheduled date | Source review; no numerical OTIF test; target matches brief | PARTIAL | Add tests for late, short, split, and fully on-time cases; clarify whether the counted unit is a picking or customer order |
| Cold-chain compliance KPI | In-range receipt measurements / sensitive-product receipt measurements; target 100% | Counts compliant temperature logs divided by all sensitive-product logs; target is 99%; E2E yields 1/2 = 50% | `test_demo_purchase_to_customer_lot_traceability` asserts 50%; target test asserts 99%; live result is 0/0 rendered as 0% | PARTIAL | Align the 100% target; distinguish “no readings yet” from a measured 0% compliance result |
| KPI history and dashboard | Daily history, dashboard cards, and comparison with objectives | Daily cron upserts one snapshot per company/day; live menus and dashboard/history views are active; one all-zero snapshot exists | Odoo ORM and web menu/view checks; test verifies daily snapshot creation, not multi-day history or rendered charts | PARTIAL | Generate real transactions on a demo database and visually verify chart/cards before recording evidence |
| Scheduled actions | Daily alert and KPI jobs run automatically | Two `ir.cron` rows active at one-day interval; live last-call fields show 14 Dec and next call on 15 Dec | Read-only ORM inspection; no evidence yet of a successful 15 Dec execution | PARTIAL | Verify after the next cron run and capture `lastcall`/result or a UI screenshot |
| Tests run without seeded demo data | Addon tests should create their own prerequisites on a fresh test database | `setUpClass()` searches for Cold Storage and Quarantine but does not create them; receipt tests require those locations | Source inspection at `tests/test_cold_chain.py:17-21`; the passing test run used the initialized/seeded database | PARTIAL | Create the required locations in test setup or use a fixture; verify tests after addon install without `setup_data.py` |
| Full urgent-Nador scenario | Order, automatic replenishment, 12 °C rejection/quarantine/alert, 5 °C replacement, delivery, traceability, updated KPIs | E2E test creates a sale, two POs/receipts, blocked bad lot, compliant replacement and delivery. It manually creates the POs; the 20-unit sale starts from 36 units, so it does not stock out and test asserts `pharmatrace_stockout` is false; no cold-chain alert is asserted | `test_demo_purchase_to_customer_lot_traceability` passes its tested assertions; current live DB has no scenario documents | PARTIAL | Make the story internally consistent, test procurement and alert behavior, then replay it in the actual UI and preserve screenshots/video |
| Single-command demo bootstrap | Script configures Odoo and loads company data without manual setup | `setup_data.ps1` loads data only after Docker, database, base apps, and addon are initialized; README requires a separate initialization command | Source and README review | PARTIAL | Add a safe bootstrap wrapper or clearly state the two-stage setup; do not claim one command installs everything |
| French user interface | Demonstration screens should support the French report/video | Custom view labels, menus, selection values, and errors are English; there is no `i18n/fr.po` | Source/repository inspection | PARTIAL | Add a French translation catalog for the custom module and set the demo user's language to French |
| Windows setup prerequisites | Windows setup instructions list all required tools | `setup_data.ps1` pipes source through `python -c`; README lists Docker/PowerShell but not Python | Source and README inspection | PARTIAL | Replace the wrapper pipeline with a Python-free method or document Python as a prerequisite |
| Database backup before video | Repeatable backup/restore of demo data before each recording | No backup/restore script or `backups/` workflow is present; README warns against `docker compose down -v` but that is not a database backup | Repository file inventory and README review | FAIL | Add and test a `pg_dump`/restore procedure before filming; keep backup files out of Git |
| Academic design report | Need analysis/diagnosis, functional specification, solution, scenario simulation, KPI table | No academic report is present; README is technical setup documentation, not the required design report | Repository inventory | FAIL | Prepare the French report using the professor's required sections and verified test evidence |
| Architecture and logistics/information flow diagram | Show physical flow and Odoo information flow | README Mermaid diagram shows Browser → Odoo → addon/PostgreSQL at a high level; no five-step physical/logistics flow diagram is included | README inspection | PARTIAL | Add the requested logistics and information-flow diagram to report/slides |
| 10-minute oral presentation | Defend the problem, solution, architecture, KPI and demo | No slide deck or timed presentation is in the project | Repository inventory | FAIL | Prepare slides for approximately 10 minutes and rehearse with the video embedded |
| 3-minute video and screenshots | Recorded Odoo demonstration embedded in slides; captures support report | No video or screenshots are present. Visual UI walkthrough could not be captured in this audit | Repository inventory and computer-use tool failure | FAIL | Record a 3-minute UI demo and capture screens during the same verified scenario |
| Optional supplier score | Supplier delay/performance score is secondary | Not implemented | Source inventory | FAIL (optional) | Leave out or add only if mandatory work is complete |
| Barcode and IoT | These are secondary/out of scope for Community demo | No barcode app integration or connected sensor; manual temperature entry is documented | Manifest and source review | PASS (scope handled) | Describe as future work, not delivered functionality |

## KPI formula review

| KPI | Code formula | Audit note |
|---|---|---|
| Stockout rate | `stockout_lines / total_order_lines * 100` | A persistent Boolean marks a sale line short at confirmation or later scan. This measures affected lines, not shortage quantity. In the E2E story the sale is fully available, so the stockout KPI is not exercised. |
| Service rate | `on_time_full_qty / total_ordered_qty * 100` | Numerator adds an entire line only after full delivery and on-time completed pickings. Partial quantities do not contribute. This is a defensible line-level definition only if stated explicitly; it is not numerically tested. |
| Average delivery time | Mean `(picking.date_done - sale.date_order)` in hours | Calculated per completed outgoing picking, so split deliveries count separately. No deterministic date test is present. |
| OTIF | `otif_deliveries / total_delivery_count * 100` | The unit is a completed outgoing picking, not a sales order. The deadline can fall back to scheduled date. State this clearly and test split/late/backorder cases. |
| Cold-chain compliance | `compliant_logs / sensitive_logs * 100` | E2E verifies 1 compliant of 2 attempts = 50%. No readings produces 0%, which is visually indistinguishable from measured total non-compliance unless the counts are shown. |

## Prioritized improvements

### Critical

1. **Make the pushed repository installable.** `addons/pharmatrace/data/logistics_cron.xml` is ignored and absent from `origin/main`, even though the addon manifest requires it. The advisor's clean-clone install claim cannot refer to the exact pushed tree unless the missing file was supplied separately.
2. **Stop quarantined inventory from being sold.** A rolled-back live probe confirmed that stock in `OPD/Stock/Quarantine` is reserved by an outgoing order. Move Quarantine outside the warehouse stock subtree and test reservation exclusion.
3. **Prevent a non-compliant lot from being cleared by editing its reading.** A rolled-back live probe confirmed that changing 12 °C to 5 °C changes status to compliant, validates the receipt into Quarantine, and lets a sale reserve the lot. Preserve the exception history and ensure consistent status/location.
4. **Make the 12 °C handling claim accurate.** The normal blocked flow does not post stock into Quarantine. Choose a controlled quarantine receipt/return design and test the physical stock state.
5. **Generate the cold-chain alert promised by the scenario.** The alert type exists but no code creates it; test the assigned activity and duplicate behavior.
6. **Reconcile the “stockout” scenario with the quantities.** The tested 36-unit opening balance covers the 20-unit urgent order. It falls below the 25-unit minimum, but it is not a stockout and the test explicitly expects the stockout flag to be false. Either change the story/wording to “below reorder point” or design a true shortage and make quantities/replenishment consistent.
7. **Complete the professor's required deliverables:** French design report, logistics/information-flow figure, 10-minute slide deck, 3-minute Odoo video, and screenshots. These do not currently exist.
8. **Add a pre-video database backup and restore procedure** and rehearse restoring it.

### Important

1. Align dashboard targets with the brief (stockout `<2%`, average delivery `≤24 h`, cold-chain compliance `100%`) or document justified alternatives; current targets are 5%, 48 h, and 99%.
2. Add deterministic tests for service-rate, average delivery time, OTIF, KPI targets, cron execution, user/timestamp audit fields, and alert severity/assignment.
3. Avoid presenting seeded 5 °C lot fields as measured receipts without matching audit logs; label them as assumed opening inventory or create explicitly sourced opening records.
4. Handle an amended compliant measurement after an out-of-range reading so the move-line destination, lot status, and audit records cannot contradict each other.
5. Visually replay the UI flow. Current API evidence confirms active views and menus, but there are no screenshots and the live DB contains no completed transaction scenario.
6. Consider an explicit FEFO strategy for Ambient Storage, and correct alert ordering to use an explicit severity rank rather than lexical text ordering.
7. Reconcile the eight active reorder rules in the current database. The advisor reports one 64-unit auto request in a separate shell run, but that behavior is not asserted by the committed test and duplicate active rules can create duplicate procurement/alerts.

### Optional

- Supplier performance score (the brief makes this secondary).
- Email delivery after SMTP configuration and a test message (the brief makes this secondary; activities are implemented).
- French UI translations, barcode workflows, and connected temperature sensors as future enhancements; do not imply these are currently delivered.

## Feasibility before 20 December 2026

There are five calendar days remaining on the audit date. A focused completion is **feasible but tight** if the team works in parallel:

- **15–16 Dec:** reconcile reorder rules; settle quarantine semantics; add the missing cold-chain alert; align KPI targets and add focused regression tests.
- **17 Dec:** initialize a clean demo database, run the corrected scenario in the actual Odoo UI, verify one replenishment, and capture screenshots; create and test backup/restore.
- **18 Dec:** complete the French design report with the diagnosis, requirements, architecture/flow diagram, simulation, and KPI table.
- **19 Dec:** finish/edit the three-minute video, embed it in the 10-minute presentation, and rehearse.
- **20 Dec:** final check and submission.

This estimate assumes no further Odoo compatibility defects and that the group can record/edit promptly. The audit does not claim the missing work has been completed.

## Post-remediation verification

This section supersedes the baseline statuses where noted. It records the changes made after the original audit and the checks run on 15 December 2026.

| Finding | Remediation and current evidence | Result |
|---|---|---|
| Cron XML excluded from the repository | Anchored the ignore pattern to `/data/`; `addons/pharmatrace/data/logistics_cron.xml` is now tracked and loads during module update and a fresh database install. | Resolved |
| Quarantined stock included in available warehouse stock | Setup now keeps Quarantine as a sibling of `OPD/Stock` under `OPD`; read-only ORM check confirmed `Quarantine` parent is `OPD`. A regression test confirms the quarantined lot cannot be reserved or delivered. | Resolved in tested flows |
| Bad receipt had no posted quarantine stock | Normal validation remains blocked. A guarded **Receive into Quarantine** action posts the isolated receipt; the test verifies quantity on-hand at Quarantine. | Resolved in tested flows |
| Reading correction could release rejected lot | The system preserves a permanent exception flag, audit history, lot state and destination. A 5 °C correction after 12 °C remains quarantined. A caller-provided RPC context cannot bypass validation. | Resolved in tested flows |
| No cold-chain alert | Out-of-range measurement creates a high severity alert and assigned activity. The correction test verifies the alert and audit log count. | Resolved in tests |
| Duplicate seeded reorder rules | Setup deactivates duplicate child-location rules without deleting records. Live database check confirms four active seeded rules, one per product, at `OPD/Stock`. | Resolved for seeded products |
| KPI objectives and opening-lot assumptions | Targets now refresh on every snapshot. Live snapshot uses `<2%`, `≤24h`, `≥95%` OTIF and `100%` cold-chain. Refrigerated opening lots are labeled `opening_assumed` and carry no invented temperature/time/user fields. | Resolved |
| French UI and daily-user guidance | Added `i18n/fr.po`; setup activates French and sets the current user to `fr_FR`. Added the French daily guide and presentation storyboard. | Implemented; standard Odoo labels depend on language packs |
| Tests depended on seeded demo data | Tests create warehouse locations and the low-stock orderpoint when absent. | Fresh database test passes |
| Backup/restore workflow absent | Added PowerShell scripts. Created a post-fix custom-format PostgreSQL backup and restored it into a separate verification database; active database remained intact. Backup files are ignored by Git. | Restore verified |
| Required French report | Added `RAPPORT_CONCEPTION.md` with scope, architecture, physical/information flow, behavior, KPI definitions, tests, and limitations. | Draft report included |
| Presentation/video/screenshots | Added `PRESENTATION_ORALE.md` with a 10-minute slide plan and a concrete Odoo capture checklist. Browser capture initialization failed in this environment; no video or screenshots are claimed or included. | **Recording and screenshots still require a real Odoo UI capture** |
| Automatic replenishment demonstration | The current tests verify stockout and standard traceability; the end-to-end scenario still creates purchase orders manually. The seeded rules exist, but an actual automatic RFQ quantity has not been independently validated as part of this remediation. | **Needs a dedicated procurement replay/test** |
| Full KPI formula coverage | Targets and selected indicators are tested; a deterministic matrix for partial, split, late service and OTIF outcomes remains outstanding. | Partial |

### Verification record

- `docker compose config --quiet` passed.
- `scripts/test_module.ps1`: 11 Odoo test methods, 0 failed and 0 errors on the existing database.
- Fresh database `pharmatrace_cleanverify_20261215`: addon installed without setup data; 11 test methods, 0 failed and 0 errors.
- The same clean-install suite passed again after adding audit timestamp/user checks and RPC-context bypass coverage.
- `scripts/setup_data.ps1` completed on the active `pharmatrace` database. Read-only ORM queries confirmed `fr_FR`, the Quarantine hierarchy, four active seeded orderpoints, assumed opening status for refrigerated lots, current KPI targets, and both scheduled jobs.
- `scripts/backup_db.ps1` created a backup; `scripts/restore_db.ps1` restored it successfully to `pharmatrace_restore_verify_20261215`, without replacing the active database.
- `git diff --check` passed. Browser screenshots were not captured; API and ORM verification are not presented as visual evidence.
