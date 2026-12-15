"""Idempotently seed PharmaTrace demo data from an Odoo shell.

Run from the project root with:
    Get-Content -Raw scripts/setup_data.py | docker compose exec -T odoo sh -c 'odoo shell ...'

This script uses Odoo's ORM and Inventory adjustment workflow. Re-running it
sets each seed lot back to its declared opening quantity; it does not delete
records or add the quantities again.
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
if env.user.lang != "fr_FR":
    env.user.sudo().write({"lang": "fr_FR"})

company_name = "Oriental Pharma Distribution"
morocco = env["res.country"].search([("code", "=", "MA")], limit=1)
company.write({"name": company_name})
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
        {"name": "Oujda Central Warehouse", "code": "OPD", "company_id": company.id}
    )
else:
    warehouse.write({"name": "Oujda Central Warehouse", "code": "OPD"})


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


ambient = ensure_location("Ambient Storage", "OPD-AMB")
cold = ensure_location("Cold Storage", "OPD-COLD")
quarantine = ensure_location("Quarantine", "OPD-QUAR", parent=warehouse.view_location_id)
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
ambient_category = Category.search([("name", "=", "Pharmaceuticals — Ambient")], limit=1)
if not ambient_category:
    ambient_category = Category.create({"name": "Pharmaceuticals — Ambient"})
cold_category = Category.search([("name", "=", "Pharmaceuticals — Cold Chain")], limit=1)
if not cold_category:
    cold_category = Category.create({"name": "Pharmaceuticals — Cold Chain"})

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
        "name": "Human Insulin 100 IU/ml — 10 ml vial",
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
        "name": "MMR Vaccine — Single Dose",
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
        "name": "Paracetamol 500 mg — 20 tablets",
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
        "name": "Amoxicillin 500 mg — 16 capsules",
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

# Older seed runs placed reorder rules on the storage sublocations as well as
# the warehouse stock root. Keep those records for auditability, but disable
# them so the same nested stock is not replenished twice.
obsolete_orderpoints = env["stock.warehouse.orderpoint"].search(
    [
        ("product_id", "in", [product.id for product in seed_products.values()]),
        ("location_id", "in", [ambient.id, cold.id]),
        ("company_id", "=", company.id),
        ("active", "=", True),
    ]
)
if obsolete_orderpoints:
    obsolete_orderpoints.write({"active": False})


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
        lot_values.update(
            {
                "cold_chain_status": "opening_assumed",
                "last_received_temp": False,
                "last_temp_recorded_at": False,
                "last_temp_user_id": False,
            }
        )
    if lot:
        lot.sudo().write(lot_values)
    else:
        lot = env["stock.lot"].sudo().create(lot_values)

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
