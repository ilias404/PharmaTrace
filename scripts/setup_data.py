"""Load the PharmaTrace demonstration company into Odoo.

Run from the project root with: scripts/setup_data.ps1 (PowerShell)

Creates the company, warehouse, locations, products, partners, reorder rules,
45 days of activity history (first run only) and the opening stock.
Safe to run again: it only resets the opening stock to its initial quantities.
"""

from odoo import fields


company = env.company
language_model = env["res.lang"]
french = language_model.with_context(active_test=False).search(
    [("code", "=", "fr_FR")], limit=1
)
if not french:
    french = language_model._create_lang("fr_FR")
if not french.active:
    language_wizard = env["base.language.install"].create(
        {"lang_ids": [(6, 0, [french.id])]}
    )
    language_wizard.lang_install()
# The shell runs as the system user: switch both it and the admin login to French.
admin_user = env.ref("base.user_admin", raise_if_not_found=False)
(env.user | (admin_user or env["res.users"])).sudo().write({"lang": "fr_FR"})
# Run the rest of the script in French so alert and KPI names are created in French.
env = env(context=dict(env.context, lang="fr_FR"))
if admin_user:
    admin_user.write({"name": "Responsable logistique"})

company_name = "Oriental Pharma Distribution"
morocco = env["res.country"].search([("code", "=", "MA")], limit=1)
company.write({"name": company_name})
# Moroccan company: prices in dirhams (MAD), Moroccan time zone.
mad = env["res.currency"].with_context(active_test=False).search([("name", "=", "MAD")], limit=1)
if mad and company.currency_id != mad:
    mad.active = True
    company.currency_id = mad
    env["product.pricelist"].search([("company_id", "in", [False, company.id])]).write({"currency_id": mad.id})
if admin_user:
    admin_user.tz = "Africa/Casablanca"
company.partner_id.write(
    {
        "name": company_name,
        "street": "Zone Industrielle, Route de Taourirt",
        "city": "Oujda",
        "zip": "60000",
        "country_id": morocco.id,
    }
)
warehouse = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)
if not warehouse:
    warehouse = env["stock.warehouse"].create(
        {"name": "Entrepôt central Oujda", "code": "OPD", "company_id": company.id}
    )
else:
    warehouse.write({"name": "Entrepôt central Oujda", "code": "OPD"})


def ensure_location(name, barcode, parent=None):
    Location = env["stock.location"]
    location = Location.search(
        [
            ("name", "=", name),
            ("company_id", "=", company.id),
        ],
        limit=1,
    )
    parent = parent or warehouse.lot_stock_id
    values = {
        "name": name,
        "usage": "internal",
        "location_id": parent.id,
        "company_id": company.id,
        "barcode": barcode,
    }
    if location:
        location.write(values)
    else:
        location = Location.create(values)
    return location


ambient = ensure_location("Zone ambiante", "OPD-AMB")
cold = ensure_location("Chambre froide", "OPD-COLD")
quarantine = ensure_location("Quarantaine", "OPD-QUAR", parent=warehouse.view_location_id)
fefo = env.ref("product_expiry.removal_fefo").id
ambient.write({"removal_strategy_id": fefo})
cold.write({"removal_strategy_id": fefo})
warehouse.lot_stock_id.write({"removal_strategy_id": fefo})


def ensure_partner(code, name, city, *, supplier=False, customer=False, street=None):
    Partner = env["res.partner"]
    partner = Partner.search([("ref", "=", code)], limit=1)
    values = {
        "ref": code,
        "name": name,
        "street": street or "Centre-ville",
        "city": city,
        "zip": {"Oujda": "60000", "Nador": "62000", "Berkane": "63300", "Fès": "30000", "Rabat": "10000"}.get(city, "60000"),
        "country_id": morocco.id,
        "supplier_rank": 1 if supplier else 0,
        "customer_rank": 1 if customer else 0,
        "company_type": "company",
        "email": f"{code.lower()}@example.com",
    }
    if partner:
        partner.write(values)
    else:
        partner = Partner.create(values)
    return partner


suppliers = {
    "MEDNORD": ensure_partner("MEDNORD", "MedNord Laboratoires", "Oujda", supplier=True),
    "ATLASMED": ensure_partner("ATLASMED", "Atlas Médical Distribution", "Fès", supplier=True),
    "BIOORIENT": ensure_partner("BIOORIENT", "BioOrient Vaccines", "Rabat", supplier=True),
}
customers = {
    "ALAMAL": ensure_partner(
        "ALAMAL", "Pharmacie Al Amal", "Oujda", customer=True, street="Avenue Mohammed V"
    ),
    "NADORCLINIC": ensure_partner(
        "NADORCLINIC", "Clinique Nador Al Jadida", "Nador", customer=True, street="Boulevard Taouima"
    ),
    "BERKANECARE": ensure_partner(
        "BERKANECARE", "Centre de Santé Berkane", "Berkane", customer=True
    ),
}

Category = env["product.category"]
ambient_category = Category.search([("name", "=", "Médicaments — Ambiant")], limit=1)
if not ambient_category:
    ambient_category = Category.create({"name": "Médicaments — Ambiant"})
cold_category = Category.search([("name", "=", "Médicaments — Chaîne du froid")], limit=1)
if not cold_category:
    cold_category = Category.create({"name": "Médicaments — Chaîne du froid"})

for category, destination in (
    (ambient_category, ambient),
    (cold_category, cold),
):
    putaway = env["stock.putaway.rule"].search(
        [
            ("category_id", "=", category.id),
            ("location_in_id", "=", warehouse.lot_stock_id.id),
            ("company_id", "=", company.id),
        ],
        limit=1,
    )
    putaway_values = {
        "category_id": category.id,
        "location_in_id": warehouse.lot_stock_id.id,
        "location_out_id": destination.id,
        "company_id": company.id,
    }
    if putaway:
        putaway.write(putaway_values)
    else:
        env["stock.putaway.rule"].create(putaway_values)

product_specs = {
    "INS-100": {
        "name": "Insuline humaine 100 UI/ml — flacon 10 ml",
        "category": cold_category,
        "cold_chain": True,
        "min_temp": 2.0,
        "max_temp": 8.0,
        "expiration_days": 730,
        "alert_days": 90,
        "min_qty": 25.0,
        "max_qty": 80.0,
        "cost": 95.0,
        "price": 125.0,
        "supplier": suppliers["MEDNORD"],
        "stock_location": cold,
    },
    "VAC-MMR": {
        "name": "Vaccin ROR — dose unique",
        "category": cold_category,
        "cold_chain": True,
        "min_temp": 2.0,
        "max_temp": 8.0,
        "expiration_days": 540,
        "alert_days": 90,
        "min_qty": 15.0,
        "max_qty": 60.0,
        "cost": 140.0,
        "price": 185.0,
        "supplier": suppliers["BIOORIENT"],
        "stock_location": cold,
    },
    "PARA-500": {
        "name": "Paracétamol 500 mg — 20 comprimés",
        "category": ambient_category,
        "cold_chain": False,
        "min_temp": 2.0,
        "max_temp": 8.0,
        "expiration_days": 900,
        "alert_days": 90,
        "min_qty": 100.0,
        "max_qty": 500.0,
        "cost": 8.0,
        "price": 14.0,
        "supplier": suppliers["ATLASMED"],
        "stock_location": ambient,
    },
    "AMOX-500": {
        "name": "Amoxicilline 500 mg — 16 gélules",
        "category": ambient_category,
        "cold_chain": False,
        "min_temp": 2.0,
        "max_temp": 8.0,
        "expiration_days": 730,
        "alert_days": 90,
        "min_qty": 80.0,
        "max_qty": 300.0,
        "cost": 22.0,
        "price": 34.0,
        "supplier": suppliers["ATLASMED"],
        "stock_location": ambient,
    },
}

seed_products = {}
for code, spec in product_specs.items():
    Product = env["product.product"]
    variant = Product.search([("default_code", "=", code)], limit=1)
    values = {
        "name": spec["name"],
        "type": "consu",
        "is_storable": True,
        "tracking": "lot",
        "categ_id": spec["category"].id,
        "sale_ok": True,
        "purchase_ok": True,
        "list_price": spec["price"],
        "standard_price": spec["cost"],
        "use_expiration_date": True,
        "expiration_time": spec["expiration_days"],
        "alert_time": spec["alert_days"],
        "removal_time": 30,
        "responsible_id": admin_user.id if admin_user else env.user.id,
        "requires_cold_chain": spec["cold_chain"],
        "cold_chain_min_temp": spec["min_temp"],
        "cold_chain_max_temp": spec["max_temp"],
    }
    if variant:
        template = variant.product_tmpl_id
        template.write(values)
    else:
        template = env["product.template"].create(values)
        variant = template.product_variant_id
    if variant.default_code != code:
        variant.default_code = code
    seed_products[code] = variant

    supplier_line = env["product.supplierinfo"].search(
        [
            ("product_tmpl_id", "=", template.id),
            ("partner_id", "=", spec["supplier"].id),
            ("company_id", "=", company.id),
        ],
        limit=1,
    )
    supplier_values = {
        "product_tmpl_id": template.id,
        "partner_id": spec["supplier"].id,
        "min_qty": 1.0,
        "price": spec["cost"],
        "delay": 3,
        "company_id": company.id,
        "currency_id": company.currency_id.id,
    }
    if supplier_line:
        supplier_line.write(supplier_values)
    else:
        env["product.supplierinfo"].create(supplier_values)

    orderpoint = env["stock.warehouse.orderpoint"].search(
        [
            ("product_id", "=", variant.id),
            ("location_id", "=", warehouse.lot_stock_id.id),
            ("company_id", "=", company.id),
        ],
        limit=1,
    )
    orderpoint_values = {
        "product_id": variant.id,
        "location_id": warehouse.lot_stock_id.id,
        "warehouse_id": warehouse.id,
        "company_id": company.id,
        "product_min_qty": spec["min_qty"],
        "product_max_qty": spec["max_qty"],
        "trigger": "auto",
    }
    if orderpoint:
        orderpoint.write(orderpoint_values)
    else:
        env["stock.warehouse.orderpoint"].create(orderpoint_values)


# ---------------------------------------------------------------------------
# Activity history (runs once)
# ---------------------------------------------------------------------------
# The dashboard needs a "before" picture of the 4 problems: late deliveries,
# stock-outs and one cold-chain incident. Everything is created through the
# normal Odoo flows (purchase -> receipt with temperature -> sale -> delivery),
# then dated in the past. Each historical lot is fully delivered, so the
# history leaves no stock behind.
import random
from datetime import timedelta

HISTORY_DAYS = 45  # 45 days of activity, so every 30-day KPI window is full
history_done = env["sale.order"].search_count([("client_order_ref", "=like", "HIST-%")])
if not history_done:
    # Pause automatic reordering while the past is replayed, so it leaves no
    # draft purchase requests behind. It is switched back on at the end.
    seed_orderpoints = env["stock.warehouse.orderpoint"].search(
        [("product_id", "in", [product.id for product in seed_products.values()])]
    )
    seed_orderpoints.write({"trigger": "manual"})
    rng = random.Random(2026)
    now = fields.Datetime.now().replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(days=HISTORY_DAYS)
    customer_list = list(customers.values())
    qty_range = {"INS-100": (2, 4), "VAC-MMR": (2, 4), "PARA-500": (10, 30), "AMOX-500": (5, 15)}

    # 1. Plan the customer orders: 1 or 2 per day, about 1 in 5 delivered late.
    orders = []
    for day in range(HISTORY_DAYS, 0, -1):
        for _index in range(rng.choice((1, 1, 2))):
            order_date = now - timedelta(days=day) + timedelta(hours=rng.randint(-2, 6))
            code = rng.choice(list(qty_range))
            late = rng.random() < 0.2
            delay = timedelta(hours=rng.randint(72, 100)) if late else timedelta(hours=rng.randint(4, 20))
            orders.append(
                {
                    "date": order_date,
                    "code": code,
                    "qty": rng.randint(*qty_range[code]),
                    "customer": rng.choice(customer_list),
                    "done": order_date + delay,
                    "late": late,
                }
            )
    # Two recent late orders were caused by a stock-out.
    for order in [o for o in orders if o["late"] and o["date"] > now - timedelta(days=25)][:2]:
        order["stockout"] = True

    # 2. Plan one supplier receipt per product and per week, sized to that week's demand.
    receipts = []
    for week in range(HISTORY_DAYS // 7 + 1):
        week_start = start + timedelta(days=7 * week)
        week_end = week_start + timedelta(days=7)
        for code in qty_range:
            qty = sum(o["qty"] for o in orders if o["code"] == code and week_start <= o["date"] < week_end)
            if qty:
                receipts.append(
                    {
                        "date": week_start - timedelta(hours=6),
                        "code": code,
                        "qty": qty,
                        "lot": f"HIST-{code}-W{week + 1}",
                        "temp": round(rng.uniform(3.5, 6.5), 1),
                    }
                )
    # One refrigerated delivery arrived too warm: it is received into Quarantine.
    receipts.append(
        {
            "date": now - timedelta(days=12),
            "code": "VAC-MMR",
            "qty": 10,
            "lot": "HIST-VAC-MMR-REJ",
            "temp": 10.5,
            "rejected": True,
        }
    )

    def backdate_picking(picking, done, deadline=None):
        values = {"date_done": done, "scheduled_date": deadline or done}
        if deadline:
            values["date_deadline"] = deadline
        picking.write(values)
        picking.move_ids.write({"date": done})
        picking.move_line_ids.write({"date": done})

    def history_receipt(spec):
        product = seed_products[spec["code"]]
        purchase = env["purchase.order"].create(
            {
                "partner_id": product_specs[spec["code"]]["supplier"].id,
                "order_line": [(0, 0, {"product_id": product.id, "product_qty": spec["qty"]})],
            }
        )
        purchase.button_confirm()
        receipt = purchase.picking_ids[:1]
        line = receipt.move_line_ids[:1]
        values = {"lot_name": spec["lot"], "quantity": spec["qty"]}
        if product.requires_cold_chain:
            values["measured_temperature"] = spec["temp"]
        line.write(values)
        if spec.get("rejected"):
            receipt.action_validate_to_quarantine()
            env["pharmatrace.logistics.alert"].search(
                [("alert_type", "=", "cold_chain"), ("name", "like", spec["lot"])]
            ).action_close()
        else:
            receipt.button_validate()
        purchase.write({"date_order": spec["date"], "date_approve": spec["date"]})
        backdate_picking(receipt, spec["date"])
        logs = env["pharmatrace.temperature.log"].search([("picking_id", "=", receipt.id)])
        reader = admin_user or env.user
        logs.write({"recorded_at": spec["date"], "user_id": reader.id})
        if line.lot_id and product.requires_cold_chain:
            line.lot_id.write({"last_temp_recorded_at": spec["date"], "last_temp_user_id": reader.id})

    def history_order(spec):
        product = seed_products[spec["code"]]
        order = env["sale.order"].create(
            {
                "partner_id": spec["customer"].id,
                "client_order_ref": "HIST-%s" % spec["date"].strftime("%Y%m%d%H%M"),
                "order_line": [(0, 0, {"product_id": product.id, "product_uom_qty": spec["qty"]})],
            }
        )
        order.action_confirm()
        delivery = order.picking_ids[:1]
        delivery.action_assign()
        delivery.move_ids.write({"picked": True})
        delivery.button_validate()
        promised = spec["date"] + timedelta(days=1)
        order.write({"date_order": spec["date"], "commitment_date": promised})
        if spec.get("stockout"):
            order.order_line.write({"pharmatrace_stockout": True})
        backdate_picking(delivery, spec["done"], promised)

    events = [(r["date"], 0, r) for r in receipts] + [(o["date"], 1, o) for o in orders]
    for _date, kind, spec in sorted(events, key=lambda event: (event[0], event[1])):
        if kind == 0:
            history_receipt(spec)
        else:
            history_order(spec)

    seed_orderpoints.write({"trigger": "auto"})
    leftover_requests = env["purchase.order"].search([("state", "in", ("draft", "sent"))])
    leftover_requests.button_cancel()
    leftover_requests.unlink()

    # One KPI snapshot per past day, so the history graph shows a trend.
    for day in range(29, 0, -1):
        env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot(fields.Date.today() - timedelta(days=day))
    print(f"History created: {len(orders)} customer orders, {len(receipts)} supplier receipts.")




lot_specs = [
    ("INS-100", "INS-OUJ-2601", "2027-06-30", 18.0),
    ("INS-100", "INS-OUJ-2602", "2028-04-30", 18.0),
    ("VAC-MMR", "VAC-OUJ-2601", "2027-05-30", 24.0),
    ("VAC-MMR", "VAC-OUJ-2602", "2028-01-30", 24.0),
    ("PARA-500", "PARA-OUJ-2601", "2027-01-15", 250.0),
    ("PARA-500", "PARA-OUJ-2602", "2027-10-10", 250.0),
    ("AMOX-500", "AMOX-OUJ-2601", "2027-02-20", 150.0),
    ("AMOX-500", "AMOX-OUJ-2602", "2027-11-22", 150.0),
]

for product_code, lot_name, expiry, quantity in lot_specs:
    product = seed_products[product_code]
    lot = env["stock.lot"].search(
        [
            ("name", "=", lot_name),
            ("product_id", "=", product.id),
            ("company_id", "=", company.id),
        ],
        limit=1,
    )
    expiry_datetime = fields.Datetime.to_datetime(f"{expiry} 12:00:00")
    lot_values = {
        "name": lot_name,
        "product_id": product.id,
        "company_id": company.id,
        "expiration_date": expiry_datetime,
    }
    if product.product_tmpl_id.requires_cold_chain:
        # Opening stock was checked on arrival: compliant at 5 °C.
        lot_values.update(
            {
                "cold_chain_status": "compliant",
                "last_received_temp": 5.0,
                "last_temp_recorded_at": fields.Datetime.now(),
                "last_temp_user_id": env.user.id,
            }
        )
    if lot:
        lot.write(lot_values)
    else:
        lot = env["stock.lot"].create(lot_values)

    location = product_specs[product_code]["stock_location"]
    quant = env["stock.quant"].search(
        [
            ("product_id", "=", product.id),
            ("location_id", "=", location.id),
            ("lot_id", "=", lot.id),
            ("company_id", "=", company.id),
            ("owner_id", "=", False),
            ("package_id", "=", False),
        ],
        limit=1,
    )
    if not quant:
        quant = env["stock.quant"].create(
            {
                "product_id": product.id,
                "location_id": location.id,
                "lot_id": lot.id,
                "inventory_quantity": quantity,
                "company_id": company.id,
            }
        )
    elif abs(quant.quantity - quantity) > 0.000001:
        quant.inventory_quantity = quantity
    if abs(quant.quantity - quantity) > 0.000001:
        quant.action_apply_inventory()

env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot()
env["pharmatrace.logistics.alert"].sudo()._cron_check_logistics_alerts()
print(f"PharmaTrace demo setup complete: {len(seed_products)} products, {len(lot_specs)} lots.")
env.cr.commit()
