"""Capture Odoo 19 model fields to /tmp for setup implementation checks."""

lines = []
for model_name in (
    "stock.warehouse",
    "stock.location",
    "stock.lot",
    "stock.quant",
    "product.template",
    "product.product",
    "stock.move.line",
    "stock.picking",
    "stock.warehouse.orderpoint",
):
    model = env[model_name]
    lines.append(f"\n{model_name}")
    lines.append(", ".join(sorted(model._fields)))

lines.append("\nWarehouses:")
for warehouse in env["stock.warehouse"].search([]):
    lines.append(f"{warehouse.id} {warehouse.name} {warehouse.code} {warehouse.company_id.name}")

with open("/tmp/pharmatrace-models.txt", "w", encoding="utf-8") as report:
    report.write("\n".join(lines))
