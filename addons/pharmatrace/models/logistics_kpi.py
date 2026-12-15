from odoo import api, fields, models, _


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    pharmatrace_stockout = fields.Boolean(
        string="Stockout at Confirmation",
        readonly=True,
        copy=False,
        index=True,
        help="The order line could not be fully supplied when the sales order was confirmed.",
    )


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _action_confirm(self):
        result = super()._action_confirm()
        self._mark_pharmatrace_stockouts()
        return result

    def _mark_pharmatrace_stockouts(self):
        for line in self.mapped("order_line").filtered(
            lambda item: item.product_id.is_storable and item.product_uom_qty > 0
        ):
            moves = line.move_ids.filtered(lambda move: move.state not in ("done", "cancel"))
            if any(
                move.product_uom_qty - move.forecast_availability > 0.000001
                for move in moves
            ):
                line.pharmatrace_stockout = True


class PharmaTraceKpiSnapshot(models.Model):
    _name = "pharmatrace.kpi.snapshot"
    _description = "PharmaTrace Daily Logistics KPI Snapshot"
    _order = "snapshot_date desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    snapshot_date = fields.Date(required=True, default=fields.Date.today, index=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, index=True)

    stockout_rate = fields.Float(string="Stockout Rate (%)", digits=(16, 2), readonly=True)
    stockout_target = fields.Float(string="Stockout Target (%)", default=2.0, readonly=True)
    stockout_lines = fields.Integer(readonly=True)
    total_order_lines = fields.Integer(readonly=True)

    service_rate = fields.Float(string="Service Rate (%)", digits=(16, 2), readonly=True)
    service_target = fields.Float(string="Service Target (%)", default=95.0, readonly=True)
    on_time_full_qty = fields.Float(string="On-Time and Full Quantity", digits=(16, 2), readonly=True)
    total_ordered_qty = fields.Float(string="Total Ordered Quantity", digits=(16, 2), readonly=True)

    avg_delivery_hours = fields.Float(string="Average Delivery Time (hours)", digits=(16, 2), readonly=True)
    avg_delivery_target_hours = fields.Float(string="Target (hours)", default=24.0, readonly=True)
    completed_deliveries = fields.Integer(readonly=True)

    otif_rate = fields.Float(string="OTIF (%)", digits=(16, 2), readonly=True)
    otif_target = fields.Float(string="OTIF Target (%)", default=95.0, readonly=True)
    otif_deliveries = fields.Integer(readonly=True)
    total_delivery_count = fields.Integer(readonly=True)

    cold_chain_compliance = fields.Float(string="Cold-Chain Compliance (%)", digits=(16, 2), readonly=True)
    cold_chain_target = fields.Float(string="Cold-Chain Target (%)", default=100.0, readonly=True)
    compliant_receipts = fields.Integer(readonly=True)
    sensitive_receipts = fields.Integer(readonly=True)

    @api.depends("snapshot_date", "company_id.name")
    def _compute_name(self):
        for snapshot in self:
            snapshot.name = _("Logistics KPIs — %(company)s — %(date)s") % {
                "company": snapshot.company_id.name or "",
                "date": fields.Date.to_string(snapshot.snapshot_date) or "",
            }

    @api.model
    def _cron_update_snapshot(self):
        company = self.env.company
        order_lines = self.env["sale.order.line"].search(
            [
                ("order_id.state", "in", ("sale", "done")),
                ("order_id.company_id", "=", company.id),
                ("display_type", "=", False),
                ("product_id.is_storable", "=", True),
                ("product_uom_qty", ">", 0),
            ]
        )

        # Recheck open, unfulfilled lines daily so shortages discovered after order
        # confirmation are included in the stockout numerator.
        for line in order_lines.filtered(
            lambda item: item.qty_delivered + 0.000001 < item.product_uom_qty
        ):
            if not line.pharmatrace_stockout and any(
                move.state not in ("done", "cancel")
                and move.product_uom_qty - move.forecast_availability > 0.000001
                for move in line.move_ids
            ):
                line.pharmatrace_stockout = True

        total_lines = len(order_lines)
        stockout_lines = len(order_lines.filtered("pharmatrace_stockout"))
        total_ordered_qty = sum(order_lines.mapped("product_uom_qty"))
        on_time_full_qty = 0.0

        for line in order_lines:
            if line.qty_delivered + 0.000001 < line.product_uom_qty:
                continue
            done_pickings = line.move_ids.mapped("picking_id").filtered(
                lambda picking: picking.picking_type_code == "outgoing" and picking.state == "done"
            )
            if not done_pickings:
                continue
            timely = True
            for picking in done_pickings:
                deadline = line.order_id.commitment_date or picking.date_deadline or picking.scheduled_date
                if not deadline or not picking.date_done or picking.date_done > deadline:
                    timely = False
                    break
            if timely:
                on_time_full_qty += line.product_uom_qty

        deliveries = self.env["stock.picking"].search(
            [
                ("company_id", "=", company.id),
                ("picking_type_code", "=", "outgoing"),
                ("state", "=", "done"),
                ("sale_id", "!=", False),
            ]
        )
        delivery_hours = []
        otif_deliveries = 0
        for picking in deliveries:
            if picking.date_done and picking.sale_id.date_order:
                hours = (picking.date_done - picking.sale_id.date_order).total_seconds() / 3600.0
                if hours >= 0:
                    delivery_hours.append(hours)

            moves = picking.move_ids.filtered(
                lambda move: move.state != "cancel" and move.product_id.is_storable
            )
            fully_delivered = bool(moves) and all(
                move.quantity + 0.000001 >= move.product_uom_qty for move in moves
            )
            deadline = picking.sale_id.commitment_date or picking.date_deadline or picking.scheduled_date
            on_time = bool(deadline and picking.date_done and picking.date_done <= deadline)
            if fully_delivered and on_time:
                otif_deliveries += 1

        sensitive_logs = self.env["pharmatrace.temperature.log"].search(
            [
                ("company_id", "=", company.id),
                ("product_id.requires_cold_chain", "=", True),
            ]
        )
        sensitive_receipts = len(sensitive_logs)
        compliant_receipts = len(sensitive_logs.filtered("compliant"))
        now_date = fields.Date.today()
        values = {
            "snapshot_date": now_date,
            "company_id": company.id,
            # Keep existing daily snapshots aligned when target definitions change.
            "stockout_target": 2.0,
            "service_target": 95.0,
            "avg_delivery_target_hours": 24.0,
            "otif_target": 95.0,
            "cold_chain_target": 100.0,
            "stockout_lines": stockout_lines,
            "total_order_lines": total_lines,
            "stockout_rate": round(100.0 * stockout_lines / total_lines, 2) if total_lines else 0.0,
            "on_time_full_qty": on_time_full_qty,
            "total_ordered_qty": total_ordered_qty,
            "service_rate": round(100.0 * on_time_full_qty / total_ordered_qty, 2) if total_ordered_qty else 0.0,
            "avg_delivery_hours": round(sum(delivery_hours) / len(delivery_hours), 2) if delivery_hours else 0.0,
            "completed_deliveries": len(deliveries),
            "otif_deliveries": otif_deliveries,
            "total_delivery_count": len(deliveries),
            "otif_rate": round(100.0 * otif_deliveries / len(deliveries), 2) if deliveries else 0.0,
            "compliant_receipts": compliant_receipts,
            "sensitive_receipts": sensitive_receipts,
            "cold_chain_compliance": round(100.0 * compliant_receipts / sensitive_receipts, 2)
            if sensitive_receipts
            else 0.0,
        }
        snapshot = self.search(
            [("snapshot_date", "=", now_date), ("company_id", "=", company.id)], limit=1
        )
        if snapshot:
            snapshot.write(values)
        else:
            snapshot = self.create(values)
        return snapshot

    def action_refresh(self):
        self.env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot()
        return {"type": "ir.actions.client", "tag": "reload"}
