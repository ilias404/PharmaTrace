from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"

    requires_cold_chain = fields.Boolean(string="Cold-Chain Product")
    cold_chain_min_temp = fields.Float(
        string="Minimum Temperature (°C)", default=2.0, digits=(16, 2)
    )
    cold_chain_max_temp = fields.Float(
        string="Maximum Temperature (°C)", default=8.0, digits=(16, 2)
    )

    @api.constrains("requires_cold_chain", "cold_chain_min_temp", "cold_chain_max_temp")
    def _check_cold_chain_temperature_range(self):
        for product in self.filtered("requires_cold_chain"):
            if product.cold_chain_min_temp >= product.cold_chain_max_temp:
                raise ValidationError(
                    _("The minimum cold-chain temperature must be below the maximum.")
                )


class StockLot(models.Model):
    _inherit = "stock.lot"

    # Three statuses only: not checked yet, compliant, quarantined.
    # Once a lot is quarantined it stays quarantined.
    cold_chain_status = fields.Selection(
        [
            ("pending", "Not Yet Verified"),
            ("compliant", "Compliant"),
            ("quarantined", "Quarantined"),
        ],
        string="Cold-Chain Status",
        default="pending",
        readonly=True,
        copy=False,
        index=True,
    )
    last_received_temp = fields.Float(
        string="Last Receipt Temperature (°C)", digits=(16, 2), readonly=True, copy=False
    )
    last_temp_recorded_at = fields.Datetime(string="Temperature Recorded At", readonly=True, copy=False)
    last_temp_user_id = fields.Many2one(
        "res.users", string="Temperature Recorded By", readonly=True, copy=False
    )


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    measured_temperature = fields.Float(
        string="Receipt Temperature (°C)", digits=(16, 2), copy=False
    )
    temperature_recorded_at = fields.Datetime(string="Temperature Recorded At", readonly=True, copy=False)
    temperature_user_id = fields.Many2one("res.users", string="Recorded By", readonly=True, copy=False)
    temperature_status = fields.Selection(
        [
            ("not_required", "Not Required"),
            ("pending", "Measurement Required"),
            ("compliant", "Compliant"),
            ("quarantined", "Quarantined"),
        ],
        string="Cold-Chain Check",
        compute="_compute_temperature_status",
        store=True,
    )

    @api.depends(
        "product_id.requires_cold_chain",
        "product_id.cold_chain_min_temp",
        "product_id.cold_chain_max_temp",
        "measured_temperature",
        "temperature_recorded_at",
        "lot_id.cold_chain_status",
    )
    def _compute_temperature_status(self):
        for line in self:
            product = line.product_id
            if not product.requires_cold_chain or line.picking_code != "incoming":
                line.temperature_status = "not_required"
            elif line.lot_id.cold_chain_status == "quarantined":
                # A lot that was out of range once stays quarantined,
                # even if someone types a new, correct temperature.
                line.temperature_status = "quarantined"
            elif not line.temperature_recorded_at:
                line.temperature_status = "pending"
            elif product.cold_chain_min_temp <= line.measured_temperature <= product.cold_chain_max_temp:
                line.temperature_status = "compliant"
            else:
                line.temperature_status = "quarantined"

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        for line, values in zip(lines, vals_list):
            if "measured_temperature" in values:
                line._register_temperature_reading()
        return lines

    def write(self, vals):
        if "measured_temperature" in vals and self.filtered(lambda line: line.state in ("done", "cancel")):
            raise UserError(_("A completed receipt temperature cannot be changed."))
        result = super().write(vals)
        if "measured_temperature" in vals:
            for line in self:
                line._register_temperature_reading()
        return result

    def _register_temperature_reading(self):
        """Record a receipt temperature: update the lot, log the reading,
        and send out-of-range lots to Quarantine with an alert."""
        self.ensure_one()
        product = self.product_id
        if not product.requires_cold_chain or not self.picking_id:
            return
        if self.picking_code != "incoming" or self.state in ("done", "cancel"):
            return

        temperature = self.measured_temperature
        compliant = product.cold_chain_min_temp <= temperature <= product.cold_chain_max_temp

        # Find or create the lot typed on the receipt line.
        lot = self.lot_id
        if not lot and self.lot_name:
            lot = self.env["stock.lot"].search(
                [
                    ("name", "=", self.lot_name),
                    ("product_id", "=", product.id),
                    ("company_id", "in", [False, self.company_id.id]),
                ],
                limit=1,
            )
            if not lot:
                lot_values = {
                    "name": self.lot_name,
                    "product_id": product.id,
                    "company_id": self.company_id.id,
                }
                if self.expiration_date:
                    lot_values["expiration_date"] = self.expiration_date
                lot = self.env["stock.lot"].create(lot_values)

        quarantined = not compliant or lot.cold_chain_status == "quarantined"
        now = fields.Datetime.now()
        line_values = {"temperature_recorded_at": now, "temperature_user_id": self.env.user.id}
        if lot:
            line_values["lot_id"] = lot.id
        quarantine = self.env["stock.location"]
        if quarantined:
            quarantine = self.picking_id._pharmatrace_quarantine_location()
            if not quarantine:
                raise UserError(_("Create an internal location named Quarantaine first."))
            line_values["location_dest_id"] = quarantine.id
        super(StockMoveLine, self).write(line_values)

        if lot:
            lot.write(
                {
                    "cold_chain_status": "quarantined" if quarantined else "compliant",
                    "last_received_temp": temperature,
                    "last_temp_recorded_at": now,
                    "last_temp_user_id": self.env.user.id,
                }
            )
        self.env["pharmatrace.temperature.log"].sudo().create(
            {
                "picking_id": self.picking_id.id,
                "move_line_id": self.id,
                "product_id": product.id,
                "lot_id": lot.id,
                "lot_name": lot.name or self.lot_name,
                "company_id": self.company_id.id,
                "temperature": temperature,
                "recorded_at": now,
                "user_id": self.env.user.id,
                "compliant": compliant,
                "quarantine_location_id": quarantine.id,
            }
        )
        if not compliant:
            self.env["pharmatrace.logistics.alert"].sudo()._upsert_alert(
                "cold_chain",
                "stock.lot" if lot else "stock.picking",
                lot or self.picking_id,
                _("Cold-chain exception: %s") % (lot.name if lot else self.picking_id.name),
                "high",
                _(
                    "Receipt %(picking)s recorded %(temperature).2f °C for %(product)s. "
                    "Allowed range: %(minimum).2f–%(maximum).2f °C. Keep the batch isolated in Quarantine."
                )
                % {
                    "picking": self.picking_id.name,
                    "temperature": temperature,
                    "product": product.display_name,
                    "minimum": product.cold_chain_min_temp,
                    "maximum": product.cold_chain_max_temp,
                },
                product.responsible_id or self.env.user,
            )


class PharmaTraceTemperatureLog(models.Model):
    _name = "pharmatrace.temperature.log"
    _description = "PharmaTrace Cold-Chain Temperature Audit"
    _order = "recorded_at desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    picking_id = fields.Many2one("stock.picking", required=True, ondelete="restrict", index=True)
    move_line_id = fields.Many2one("stock.move.line", ondelete="set null", index=True)
    product_id = fields.Many2one("product.product", required=True, ondelete="restrict", index=True)
    lot_id = fields.Many2one("stock.lot", ondelete="restrict", index=True)
    lot_name = fields.Char(index=True)
    company_id = fields.Many2one("res.company", required=True, index=True)
    temperature = fields.Float(string="Measured Temperature (°C)", required=True, digits=(16, 2))
    recorded_at = fields.Datetime(required=True, default=fields.Datetime.now, index=True)
    user_id = fields.Many2one("res.users", required=True, default=lambda self: self.env.user)
    compliant = fields.Boolean(required=True, index=True)
    quarantine_location_id = fields.Many2one("stock.location", ondelete="restrict")

    @api.depends("picking_id.name", "recorded_at")
    def _compute_name(self):
        for record in self:
            record.name = "%s — %s" % (
                record.picking_id.name or _("Receipt"),
                fields.Datetime.to_string(record.recorded_at) or "",
            )


class StockPicking(models.Model):
    _inherit = "stock.picking"

    pharmatrace_has_quarantine_exception = fields.Boolean(
        compute="_compute_pharmatrace_has_quarantine_exception"
    )

    @api.depends("picking_type_code", "state", "move_line_ids.temperature_status", "move_line_ids.quantity")
    def _compute_pharmatrace_has_quarantine_exception(self):
        for picking in self:
            picking.pharmatrace_has_quarantine_exception = bool(
                picking.picking_type_code == "incoming"
                and picking.state not in ("done", "cancel")
                and picking.move_line_ids.filtered(
                    lambda line: line.quantity > 0 and line.temperature_status == "quarantined"
                )
            )

    def _pharmatrace_quarantine_location(self):
        self.ensure_one()
        return self.env["stock.location"].search(
            [
                ("name", "in", ("Quarantaine", "Quarantine")),
                ("usage", "=", "internal"),
                ("company_id", "in", [False, self.company_id.id]),
            ],
            limit=1,
        )

    def _pharmatrace_cold_lines(self):
        self.ensure_one()
        return self.move_line_ids.filtered(
            lambda line: line.product_id.requires_cold_chain and line.quantity > 0
        )

    def action_validate_to_quarantine(self):
        """'Receive into Quarantine' button: accept the receipt, the rejected
        lot goes physically into Quarantine and cannot be sold."""
        for picking in self:
            cold_lines = picking._pharmatrace_cold_lines()
            if not cold_lines.filtered(lambda line: line.temperature_status == "quarantined"):
                raise UserError(_("This receipt has no cold-chain exception to receive into Quarantine."))
            if cold_lines.filtered(lambda line: not line.temperature_recorded_at or not line.lot_id):
                raise UserError(_("Every refrigerated line must have a recorded temperature and lot."))
        result = True
        for picking in self:
            result = super(StockPicking, picking).button_validate()
        return result

    def button_validate(self):
        for picking in self.filtered(lambda record: record.state not in ("done", "cancel")):
            if picking.picking_type_code == "incoming":
                if picking.move_ids.filtered(
                    lambda move: move.product_id.requires_cold_chain and not move.move_line_ids
                ):
                    raise UserError(
                        _("Receipt blocked: open Detailed Operations and add a measured lot line for each refrigerated product.")
                    )
                cold_lines = picking._pharmatrace_cold_lines()
                missing = cold_lines.filtered(lambda line: not line.temperature_recorded_at)
                if missing:
                    raise UserError(
                        _("Receipt blocked: record a temperature for each refrigerated product first (%s).")
                        % ", ".join(missing.mapped("product_id.display_name"))
                    )
                if cold_lines.filtered(lambda line: not line.lot_id):
                    raise UserError(_("Receipt blocked: record a lot for every refrigerated product."))
                rejected = cold_lines.filtered(lambda line: line.temperature_status == "quarantined")
                if rejected:
                    raise UserError(
                        _(
                            "Receipt blocked: batch %(lots)s is quarantined. Use “Receive into Quarantine” "
                            "to record isolated stock; it will not be available for customer delivery."
                        )
                        % {"lots": ", ".join(rejected.mapped("lot_id.name"))}
                    )
            elif picking.picking_type_code == "outgoing":
                cold_lines = picking._pharmatrace_cold_lines()
                if cold_lines.filtered(lambda line: not line.lot_id):
                    raise UserError(_("Delivery blocked: every refrigerated product must be assigned to a lot."))
                restricted = cold_lines.filtered(
                    lambda line: line.lot_id.cold_chain_status in ("pending", "quarantined")
                )
                if restricted:
                    raise UserError(
                        _("Delivery blocked: refrigerated batch(es) %(lots)s are not released for sale.")
                        % {"lots": ", ".join(restricted.mapped("lot_id.name"))}
                    )
        return super().button_validate()
