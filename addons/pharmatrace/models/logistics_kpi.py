from datetime import datetime, time, timedelta

from odoo import api, fields, models, _

# KPIs are calculated over the last 30 days (rolling window).
KPI_WINDOW_DAYS = 30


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
        """A line is a stock-out when the stock cannot cover it at confirmation."""
        for line in self.mapped("order_line").filtered(
            lambda item: item.product_id.is_storable and item.product_uom_qty > 0
        ):
            moves = line.move_ids.filtered(lambda move: move.state not in ("done", "cancel"))
            if any(move.product_uom_qty - move.forecast_availability > 0.000001 for move in moves):
                line.pharmatrace_stockout = True


class PharmaTraceKpiSnapshot(models.Model):
    _name = "pharmatrace.kpi.snapshot"
    _description = "PharmaTrace Daily Logistics KPI Snapshot"
    _order = "snapshot_date desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    snapshot_date = fields.Date(required=True, default=fields.Date.today, index=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, index=True)

    stockout_rate = fields.Float(string="Stockout Rate (%)", digits=(16, 2), readonly=True, aggregator="avg")
    stockout_target = fields.Float(string="Stockout Target (%)", default=2.0, readonly=True)
    stockout_lines = fields.Integer(readonly=True)
    total_order_lines = fields.Integer(readonly=True)

    service_rate = fields.Float(string="Service Rate (%)", digits=(16, 2), readonly=True, aggregator="avg")
    service_target = fields.Float(string="Service Target (%)", default=95.0, readonly=True)
    on_time_full_qty = fields.Float(string="On-Time and Full Quantity", digits=(16, 2), readonly=True)
    total_ordered_qty = fields.Float(string="Total Ordered Quantity", digits=(16, 2), readonly=True)

    avg_delivery_hours = fields.Float(string="Average Delivery Time (hours)", digits=(16, 2), readonly=True, aggregator="avg")
    avg_delivery_target_hours = fields.Float(string="Target (hours)", default=24.0, readonly=True)
    completed_deliveries = fields.Integer(readonly=True)

    otif_rate = fields.Float(string="OTIF (%)", digits=(16, 2), readonly=True, aggregator="avg")
    otif_target = fields.Float(string="OTIF Target (%)", default=95.0, readonly=True)
    otif_deliveries = fields.Integer(readonly=True)
    total_delivery_count = fields.Integer(readonly=True)

    cold_chain_compliance = fields.Float(string="Cold-Chain Compliance (%)", digits=(16, 2), readonly=True, aggregator="avg")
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

    @staticmethod
    def _on_time(done, deadline):
        """Delivered on time = delivered on or before the promised day."""
        return bool(done and deadline and done.date() <= deadline.date())

    @staticmethod
    def _pct(part, total):
        return round(100.0 * part / total, 2) if total else 0.0

    @api.model
    def _cron_update_snapshot(self, as_of_date=None):
        """Compute the 5 KPIs over the 30 days ending on ``as_of_date``
        (today by default) and store them as that day's snapshot."""
        company = self.env.company
        as_of_date = as_of_date or fields.Date.today()
        is_today = as_of_date == fields.Date.today()
        end = fields.Datetime.now() if is_today else datetime.combine(as_of_date, time.max)
        start = datetime.combine(as_of_date - timedelta(days=KPI_WINDOW_DAYS - 1), time.min)

        # 1. Stock-out rate: order lines that could not be served from stock.
        order_lines = self.env["sale.order.line"].search(
            [
                ("order_id.state", "in", ("sale", "done")),
                ("order_id.company_id", "=", company.id),
                ("order_id.date_order", ">=", start),
                ("order_id.date_order", "<=", end),
                ("display_type", "=", False),
                ("product_id.is_storable", "=", True),
                ("product_uom_qty", ">", 0),
            ]
        )
        if is_today:
            # Shortages discovered after confirmation also count.
            for line in order_lines.filtered(
                lambda item: not item.pharmatrace_stockout and item.qty_delivered + 0.000001 < item.product_uom_qty
            ):
                if any(
                    move.state not in ("done", "cancel")
                    and move.product_uom_qty - move.forecast_availability > 0.000001
                    for move in line.move_ids
                ):
                    line.pharmatrace_stockout = True
        stockout_lines = len(order_lines.filtered("pharmatrace_stockout"))

        # 2. Service rate: share of ordered quantity delivered in full and on time.
        total_ordered_qty = sum(order_lines.mapped("product_uom_qty"))
        on_time_full_qty = 0.0
        for line in order_lines:
            pickings = line.move_ids.mapped("picking_id").filtered(
                lambda picking: picking.picking_type_code == "outgoing"
                and picking.state == "done"
                and picking.date_done <= end
            )
            delivered = sum(
                line.move_ids.filtered(lambda move: move.state == "done" and move.picking_id in pickings).mapped(
                    "quantity"
                )
            )
            if not pickings or delivered + 0.000001 < line.product_uom_qty:
                continue
            deadline = line.order_id.commitment_date
            if all(self._on_time(p.date_done, deadline or p.date_deadline or p.scheduled_date) for p in pickings):
                on_time_full_qty += line.product_uom_qty

        # 3 and 4. Average delivery time and OTIF, per completed delivery.
        deliveries = self.env["stock.picking"].search(
            [
                ("company_id", "=", company.id),
                ("picking_type_code", "=", "outgoing"),
                ("state", "=", "done"),
                ("sale_id", "!=", False),
                ("date_done", ">=", start),
                ("date_done", "<=", end),
            ]
        )
        delivery_hours = []
        otif_deliveries = 0
        for picking in deliveries:
            order = picking.sale_id
            if order.date_order:
                hours = (picking.date_done - order.date_order).total_seconds() / 3600.0
                if hours >= 0:
                    delivery_hours.append(hours)
            moves = picking.move_ids.filtered(lambda move: move.state != "cancel" and move.product_id.is_storable)
            in_full = bool(moves) and all(move.quantity + 0.000001 >= move.product_uom_qty for move in moves)
            deadline = order.commitment_date or picking.date_deadline or picking.scheduled_date
            if in_full and self._on_time(picking.date_done, deadline):
                otif_deliveries += 1

        # 5. Cold-chain compliance: refrigerated receipt lines where every
        # temperature reading was inside the allowed range.
        logs = self.env["pharmatrace.temperature.log"].search(
            [
                ("company_id", "=", company.id),
                ("product_id.requires_cold_chain", "=", True),
                ("recorded_at", ">=", start),
                ("recorded_at", "<=", end),
            ]
        )
        receipt_lines = {}
        for log in logs:
            key = log.move_line_id.id or ("log", log.id)
            receipt_lines[key] = receipt_lines.get(key, True) and log.compliant
        sensitive_receipts = len(receipt_lines)
        compliant_receipts = sum(1 for ok in receipt_lines.values() if ok)

        values = {
            "snapshot_date": as_of_date,
            "company_id": company.id,
            "stockout_target": 2.0,
            "service_target": 95.0,
            "avg_delivery_target_hours": 24.0,
            "otif_target": 95.0,
            "cold_chain_target": 100.0,
            "stockout_lines": stockout_lines,
            "total_order_lines": len(order_lines),
            "stockout_rate": self._pct(stockout_lines, len(order_lines)),
            "on_time_full_qty": on_time_full_qty,
            "total_ordered_qty": total_ordered_qty,
            "service_rate": self._pct(on_time_full_qty, total_ordered_qty),
            "avg_delivery_hours": round(sum(delivery_hours) / len(delivery_hours), 2) if delivery_hours else 0.0,
            "completed_deliveries": len(deliveries),
            "otif_deliveries": otif_deliveries,
            "total_delivery_count": len(deliveries),
            "otif_rate": self._pct(otif_deliveries, len(deliveries)),
            "compliant_receipts": compliant_receipts,
            "sensitive_receipts": sensitive_receipts,
            "cold_chain_compliance": self._pct(compliant_receipts, sensitive_receipts),
        }
        snapshot = self.search([("snapshot_date", "=", as_of_date), ("company_id", "=", company.id)], limit=1)
        if snapshot:
            snapshot.write(values)
        else:
            snapshot = self.create(values)
        return snapshot

    def action_refresh(self):
        self.env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot()
        return {"type": "ir.actions.client", "tag": "reload"}
