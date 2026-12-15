from odoo import api, fields, models, _


class PharmaTraceLogisticsAlert(models.Model):
    _name = "pharmatrace.logistics.alert"
    _description = "PharmaTrace Logistics Alert"
    _order = "severity_rank desc, create_date desc"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Alert", required=True, index=True)
    alert_type = fields.Selection(
        [
            ("low_stock", "Low Stock"),
            ("late_receipt", "Late Incoming Delivery"),
            ("expiration", "Approaching Expiration"),
            ("cold_chain", "Cold-Chain Exception"),
        ],
        required=True,
        default="low_stock",
        index=True,
    )
    severity = fields.Selection(
        [("low", "Low"), ("medium", "Medium"), ("high", "High")],
        required=True,
        default="medium",
        index=True,
    )
    severity_rank = fields.Integer(compute="_compute_severity_rank", store=True, index=True)
    description = fields.Text()
    user_id = fields.Many2one(
        "res.users",
        string="Responsible",
        default=lambda self: self.env.user,
        tracking=True,
    )
    date_closed = fields.Datetime(string="Closed On", readonly=True)
    source_model = fields.Selection(
        [
            ("stock.warehouse.orderpoint", "Reordering Rule"),
            ("stock.picking", "Transfer"),
            ("stock.lot", "Lot/Batch"),
        ],
        index=True,
    )
    source_res_id = fields.Integer(index=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, index=True)
    active = fields.Boolean(default=True)

    @api.depends("severity")
    def _compute_severity_rank(self):
        ranks = {"low": 1, "medium": 2, "high": 3}
        for alert in self:
            alert.severity_rank = ranks.get(alert.severity, 0)

    def action_close(self):
        self.write({"active": False, "date_closed": fields.Datetime.now()})

    @api.model
    def action_refresh_alerts(self):
        self.sudo()._cron_check_logistics_alerts()
        return {"type": "ir.actions.client", "tag": "reload"}

    @api.model
    def _upsert_alert(self, alert_type, source_model, source, name, severity, description, user):
        domain = [
            ("alert_type", "=", alert_type),
            ("source_model", "=", source_model),
            ("source_res_id", "=", source.id),
            ("company_id", "=", source.company_id.id),
        ]
        alert = self.search(domain, order="id desc", limit=1)
        values = {
            "name": name,
            "alert_type": alert_type,
            "severity": severity,
            "description": description,
            "user_id": user.id,
            "company_id": source.company_id.id,
            "source_model": source_model,
            "source_res_id": source.id,
            "active": True,
            "date_closed": False,
        }
        if alert:
            alert.write(values)
        else:
            alert = self.create(values)

        activity_model = self.env["ir.model"]._get_id("pharmatrace.logistics.alert")
        activity = self.env["mail.activity"].search(
            [
                ("res_model_id", "=", activity_model),
                ("res_id", "=", alert.id),
                ("summary", "=", "Review logistics alert"),
            ],
            limit=1,
        )
        if not activity:
            activity_type = self.env.ref("mail.mail_activity_data_warning", raise_if_not_found=False)
            if not activity_type:
                activity_type = self.env.ref("mail.mail_activity_data_todo")
            self.env["mail.activity"].create(
                {
                    "res_model_id": activity_model,
                    "res_id": alert.id,
                    "activity_type_id": activity_type.id,
                    "user_id": user.id,
                    "summary": "Review logistics alert",
                    "note": description,
                    "date_deadline": fields.Date.today(),
                }
            )
        return alert

    @api.model
    def _cron_check_logistics_alerts(self):
        company = self.env.company
        now = fields.Datetime.now()
        date_now = fields.Date.today()
        seen = set()

        for rule in self.env["stock.warehouse.orderpoint"].search(
            [("active", "=", True), ("company_id", "=", company.id)]
        ):
            if rule.qty_forecast < rule.product_min_qty:
                severity = "high" if rule.qty_on_hand <= 0 else "medium"
                product = rule.product_id
                alert = self._upsert_alert(
                    "low_stock",
                    "stock.warehouse.orderpoint",
                    rule,
                    _("Low stock: %s") % product.display_name,
                    severity,
                    _(
                        "Forecast quantity %(forecast).2f is below the minimum %(minimum).2f at %(location)s. Current on-hand quantity: %(on_hand).2f."
                    )
                    % {
                        "forecast": rule.qty_forecast,
                        "minimum": rule.product_min_qty,
                        "location": rule.location_id.complete_name,
                        "on_hand": rule.qty_on_hand,
                    },
                    product.responsible_id or self.env.user,
                )
                seen.add((alert.alert_type, alert.source_model, alert.source_res_id))

        delayed = self.env["stock.picking"].search(
            [
                ("company_id", "=", company.id),
                ("picking_type_code", "=", "incoming"),
                ("state", "not in", ("done", "cancel")),
                ("scheduled_date", "<", now),
            ]
        )
        for picking in delayed:
            days_late = (date_now - fields.Date.to_date(picking.scheduled_date)).days
            alert = self._upsert_alert(
                "late_receipt",
                "stock.picking",
                picking,
                _("Delayed incoming delivery: %s") % picking.name,
                "high" if days_late >= 7 else "medium",
                _("Incoming transfer %(transfer)s from %(supplier)s is %(days)s day(s) past its scheduled date.")
                % {
                    "transfer": picking.name,
                    "supplier": picking.partner_id.display_name or _("unknown supplier"),
                    "days": max(days_late, 0),
                },
                picking.user_id or self.env.user,
            )
            seen.add((alert.alert_type, alert.source_model, alert.source_res_id))

        expiring_lots = self.env["stock.lot"].search(
            [
                ("company_id", "=", company.id),
                ("use_expiration_date", "=", True),
                ("product_qty", ">", 0),
                ("expiration_date", ">", now),
                ("alert_date", "<=", now),
            ]
        )
        for lot in expiring_lots:
            days_left = (fields.Date.to_date(lot.expiration_date) - date_now).days
            alert = self._upsert_alert(
                "expiration",
                "stock.lot",
                lot,
                _("Batch approaching expiration: %s") % lot.name,
                "high" if days_left <= 14 else "medium",
                _("Batch %(lot)s of %(product)s expires on %(date)s. Remaining stock: %(quantity).2f.")
                % {
                    "lot": lot.name,
                    "product": lot.product_id.display_name,
                    "date": fields.Date.to_string(fields.Date.to_date(lot.expiration_date)),
                    "quantity": lot.product_qty,
                },
                lot.product_id.responsible_id or self.env.user,
            )
            seen.add((alert.alert_type, alert.source_model, alert.source_res_id))

        open_alerts = self.search(
            [
                ("company_id", "=", company.id),
                ("active", "=", True),
                ("alert_type", "in", ("low_stock", "late_receipt", "expiration")),
            ]
        )
        resolved = open_alerts.filtered(
            lambda alert: (alert.alert_type, alert.source_model, alert.source_res_id) not in seen
        )
        if resolved:
            resolved.write({"active": False, "date_closed": now})
