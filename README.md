# PharmaTrace

An Odoo 19 Community Edition demonstration for pharmaceutical logistics. PharmaTrace combines inventory traceability, cold-chain receipt controls, operational alerts, and logistics KPIs for a fictional distributor in Oujda, Morocco.

## Project objectives

- Trace medicine lots from suppliers through storage to customer deliveries.
- Record and validate cold-chain temperatures at receipt.
- Quarantine cold-chain batches with missing or out-of-range readings.
- Surface low-stock, late-receipt, and expiry risks as assigned Odoo activities.
- Summarize logistics performance in daily KPI snapshots.

## Features

- Docker Compose stack with Odoo 19 and PostgreSQL 15, using named persistent data volumes.
- Custom `pharmatrace` addon with product cold-chain limits, receipt readings, timestamp/user audit details, validation checks, batch status, and quarantine routing.
- Stock alerts for reorder thresholds, overdue inbound transfers, and lots approaching expiry; duplicate active alerts are updated rather than repeatedly created.
- KPI dashboard and daily snapshots for stockout rate, service rate, average delivery time, OTIF, and cold-chain compliance.
- Repeatable sample company setup: four products, eight lots, three suppliers, three customers, opening inventory, warehouse locations, putaway/FEFO rules, and reorder rules.
- Automated Odoo module tests for temperature enforcement, quarantine, alert behavior, stockout capture, KPIs, and an end-to-end logistics scenario.
- French translations for PharmaTrace labels and a French daily-use guide.
- PostgreSQL custom-format backup and safe restore-to-new-database PowerShell scripts.

## Architecture

```mermaid
flowchart LR
    Browser[Odoo web client] --> Odoo[Odoo 19 Community]
    Odoo --> Addon[PharmaTrace addon]
    Odoo --> PG[(PostgreSQL 15)]
    Addon --> Stock[Inventory, lots, receipts, deliveries]
    Addon --> Ops[Alerts, activities, KPI snapshots]
```

The addon extends Odoo Stock, Purchase, Sales, Mail, and Product Expiry. Odoo and PostgreSQL run as Compose services. The addon is mounted from `addons/`; helper scripts are mounted read-only into the Odoo container.

## Technologies

- Odoo 19 Community Edition
- Python (Odoo ORM and automated tests)
- XML (views, menus, scheduled jobs, access rules)
- PostgreSQL 15
- Docker Compose
- PowerShell setup and test wrappers

## Repository structure

```text
.
├── addons/pharmatrace/
│   ├── data/                 # Scheduled alert and KPI jobs
│   ├── models/               # Cold-chain, alert, and KPI models
│   ├── security/             # Access control lists and company rules
│   ├── tests/                # Odoo TransactionCase tests
│   ├── i18n/fr.po            # French translations for the custom addon
│   ├── views/                # Product, stock, alert, and KPI screens
│   └── __manifest__.py
├── scripts/
│   ├── setup_data.py         # Idempotent demo data setup via Odoo ORM
│   ├── setup_data.ps1        # Windows/Docker wrapper for demo setup
│   ├── backup_db.ps1         # Creates an ignored PostgreSQL backup under backups/
│   ├── restore_db.ps1        # Restores a backup to a separate database
│   ├── test_module.ps1       # Runs the addon test suite
│   └── inspect_models.py     # Odoo model diagnostics
├── .env.example
├── docker-compose.yml
├── GUIDE_UTILISATEUR.md      # French navigation and daily-use instructions
├── RAPPORT_CONCEPTION.md    # French design report based on verified behavior
├── PRESENTATION_ORALE.md    # Timed 10-minute presentation plan and capture checklist
└── README.md
```

## Requirements

- Docker Desktop with Linux containers and Docker Compose v2.
- PowerShell on Windows for the provided helper scripts (or equivalent Docker/Odoo commands).
- Approximately 4 GB of available memory for Docker is recommended.

## Configuration

Copy the example environment file and set a strong PostgreSQL password before starting:

```powershell
Copy-Item .env.example .env
notepad .env
```

`.env` is ignored by Git. The Odoo web port defaults to `8069`; change `ODOO_PORT` if that port is already in use. The PostgreSQL password is separate from the Odoo application login.

## Launch Odoo

From the repository root:

```powershell
docker compose up -d
docker compose ps
```

Open [http://localhost:8069](http://localhost:8069). The first Compose start creates the PostgreSQL service and starts Odoo; a new database must then be initialized with the required applications and addon. Run:

```powershell
$init = 'odoo --db_host="$HOST" --db_port="$PORT" --db_user="$USER" --db_password="$PASSWORD" --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons --database=pharmatrace --init=stock,purchase,sale_management,pharmatrace --without-demo=true --http-port=8070 --gevent-port=8073 --stop-after-init'
docker compose exec -T odoo sh -c $init
```

For a CLI-created fresh database, the initial Odoo login is commonly `admin` / `admin`; change it after the first sign-in. If this project already has an initialized `pharmatrace` database, do not initialize it again; start the services and proceed to the demo data step.

### Install or update the PharmaTrace addon

The addon is available in the container at `/mnt/extra-addons/pharmatrace`. On a fresh database, the initialization command above installs it. To update an existing database after changing addon code:

```powershell
$update = 'odoo --db_host="$HOST" --db_port="$PORT" --db_user="$USER" --db_password="$PASSWORD" --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons --database=pharmatrace --update=pharmatrace --stop-after-init --http-port=8070 --gevent-port=8073'
docker compose exec -T odoo sh -c $update
docker compose restart odoo
```

### Load the demonstration company and inventory

```powershell
.\scripts\setup_data.ps1
```

The script uses Odoo's ORM and inventory adjustment workflow. It is repeatable: it updates matched seed records and sets seeded lot quantities to their declared opening balances. It does not delete records, databases, or volumes. It enables French and selects it for the current Odoo user, keeps opening cold-chain lots explicitly marked as assumed (without fabricating temperature readings), places Quarantine outside normal warehouse stock, and deactivates duplicate child-level reorder rules for the seeded products. The wrapper locates Docker Desktop's CLI when `docker` is not on `PATH`.

### Backup and restore

Create a PostgreSQL custom-format backup before a demo or data migration:

```powershell
.\scripts\backup_db.ps1
```

Backups are written to the Git-ignored `backups/` folder. Restore to a new database without replacing the original:

```powershell
.\scripts\restore_db.ps1 -BackupPath .\backups\pharmatrace-YYYYMMDD-HHMMSS.dump
```

Review [GUIDE_UTILISATEUR.md](GUIDE_UTILISATEUR.md) for the daily Odoo workflow, KPI definitions, and menu directions. Never use `docker compose down -v` to stop the stack; it removes named volumes.

## Demo scenario

1. Open **PharmaTrace → KPI Dashboard** and inspect the current snapshot.
2. Open product `INS-100`; the demonstration starts with 36 units and a 25-unit reorder minimum.
3. Confirm a 20-unit sale for **Clinique Nador Al Jadida**. For the seeded insulin, the 36-unit opening stock leaves 16, below the 25-unit minimum. Open **Inventory → Operations → Replenishment** and order the suggested quantity to reach the 80-unit maximum; the standard Odoo replay generated a 64-unit RFQ. Use **Check for Alerts Now** and review the low-stock alert and assigned activity.
4. Create an insulin receipt with a lot and expiry date. A reading of **12 °C** blocks normal validation, routes the batch to **Quarantine**, records a non-compliant measurement attempt and creates an assigned cold-chain alert. Use the dedicated **Receive into Quarantine** action to post the physically isolated stock; it cannot be reserved for a customer delivery.
5. Receive a new replacement lot at **5 °C**. It should pass validation, use Cold Storage, and be eligible first under FEFO. Re-measuring a rejected lot does not clear its quarantine state.
6. Complete the customer delivery and inspect the lot traceability view. Refresh the dashboard to review the operational KPIs.

Odoo may show an immediate-transfer or backorder dialog depending on the quantities. Follow the transfer prompt to finish the receipt or delivery.

## Tests

Run the module tests against the running Compose database:

```powershell
.\scripts\test_module.ps1
```

The script updates the addon and runs its Odoo tests on alternate HTTP ports to avoid conflicting with the normal web service. It may take several minutes. Review the final Odoo test summary for failures or errors.

## KPI definitions and assumptions

- **Stockout rate:** confirmed storable sales lines recorded as short at confirmation or by the daily shortage scan, divided by confirmed storable sales lines. Target: `<2%`.
- **Service rate:** ordered quantity on fully delivered lines completed by the sales commitment date (or transfer deadline/scheduled date), divided by total ordered quantity.
- **Average delivery time:** hours from sales order date to completed outgoing transfer. Target: `≤24 h`.
- **OTIF:** completed outgoing transfers delivered in full and on time, divided by completed outgoing deliveries.
- **Cold-chain compliance:** compliant temperature readings divided by readings for cold-chain receipt attempts. Blocked out-of-range attempts remain in the denominator. Target: `100%`.

KPI snapshots are rolling operational totals stored once per day; scheduled actions run daily. Targets on existing snapshots are refreshed along with the metric values. A 0% compliance result with zero receipt attempts means no data has been collected yet. Demo quantities are summed in product units and are not normalized across different units of measure.

## Known limitations

- This is a demonstration implementation for a single fictional company, not a validated pharmaceutical compliance system.
- Temperature measurements are entered by staff; no physical IoT sensor integration is included.
- Alerts create Odoo activities. Email delivery requires configuring an outgoing mail server and is not set up here.
- KPI definitions are operational examples and should be reviewed before production use.
- A quarantined lot remains isolated; formal quality release, return-to-supplier, and dual approval workflows are not implemented.
- French translations cover the PharmaTrace addon; standard Odoo application labels depend on Odoo's installed language packs.
- Screenshots are not included in this repository.

## Data and secrets

Do not commit `.env`, database dumps, or local database/filestore data. Docker stores PostgreSQL and Odoo data in named volumes. Use `docker compose down` to stop the stack while retaining data; avoid `docker compose down -v`, which removes the volumes.
