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

    cold_chain_status = fields.Selection(
        [
            ("pending", "Not Yet Verified"),
            ("compliant", "Compliant"),
            ("quarantined", "Quarantined"),
        ],
        string="Cold-Chain Status",
        default="pending",
        copy=False,
        index=True,
    )
    last_received_temp = fields.Float(
        string="Last Receipt Temperature (°C)", digits=(16, 2), copy=False
    )
    last_temp_recorded_at = fields.Datetime(string="Temperature Recorded At", copy=False)
    last_temp_user_id = fields.Many2one("res.users", string="Temperature Recorded By", copy=False)


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    measured_temperature = fields.Float(
        string="Receipt Temperature (°C)", digits=(16, 2), copy=False
    )
    temperature_recorded_at = fields.Datetime(string="Temperature Recorded At", copy=False)
    temperature_user_id = fields.Many2one("res.users", string="Recorded By", copy=False)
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
    )
    def _compute_temperature_status(self):
        for line in self:
            if not line.product_id.requires_cold_chain or line.picking_code != "incoming":
                line.temperature_status = "not_required"
            elif not line.temperature_recorded_at:
                line.temperature_status = "pending"
            elif (
                line.product_id.cold_chain_min_temp
                <= line.measured_temperature
                <= line.product_id.cold_chain_max_temp
            ):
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
        result = super().write(vals)
        if "measured_temperature" in vals:
            for line in self:
                line._register_temperature_reading()
        return result

    def _register_temperature_reading(self):
        self.ensure_one()
        if not self.product_id.requires_cold_chain or not self.picking_id:
            return
        if self.picking_code != "incoming" or self.state in ("done", "cancel"):
            return

        temperature = self.measured_temperature
        compliant = (
            self.product_id.cold_chain_min_temp
            <= temperature
            <= self.product_id.cold_chain_max_temp
        )
        recorded_at = fields.Datetime.now()
        line_values = {
            "temperature_recorded_at": recorded_at,
            "temperature_user_id": self.env.user.id,
        }
        quarantine = self.env["stock.location"]
        if not compliant:
            quarantine = quarantine.search(
                [
                    ("name", "=", "Quarantine"),
                    ("usage", "=", "internal"),
                    ("company_id", "in", [False, self.company_id.id]),
                ],
                limit=1,
            )
            if not quarantine:
                raise UserError(
                    _("Create an internal location named Quarantine before recording an out-of-range receipt.")
                )
            line_values["location_dest_id"] = quarantine.id

        lot = self.lot_id
        if not lot and self.lot_name:
            lot = self.env["stock.lot"].search(
                [
                    ("name", "=", self.lot_name),
                    ("product_id", "=", self.product_id.id),
                    ("company_id", "in", [False, self.company_id.id]),
                ],
                limit=1,
            )
            if not lot:
                lot_values = {
                    "name": self.lot_name,
                    "product_id": self.product_id.id,
                    "company_id": self.company_id.id,
                }
                if self.expiration_date:
                    lot_values["expiration_date"] = self.expiration_date
                lot = self.env["stock.lot"].create(lot_values)
            line_values["lot_id"] = lot.id

        super(StockMoveLine, self).write(line_values)
        if lot:
            lot.write(
                {
                    "cold_chain_status": "compliant" if compliant else "quarantined",
                    "last_received_temp": temperature,
                    "last_temp_recorded_at": recorded_at,
                    "last_temp_user_id": self.env.user.id,
                }
            )
        self.env["pharmatrace.temperature.log"].sudo().create(
            {
                "picking_id": self.picking_id.id,
                "move_line_id": self.id,
                "product_id": self.product_id.id,
                "lot_id": lot.id,
                "lot_name": lot.name or self.lot_name,
                "company_id": self.company_id.id,
                "temperature": temperature,
                "recorded_at": recorded_at,
                "user_id": self.env.user.id,
                "compliant": compliant,
                "quarantine_location_id": quarantine.id if quarantine else False,
            }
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

    def button_validate(self):
        for picking in self.filtered(
            lambda record: record.picking_type_code == "incoming" and record.state not in ("done", "cancel")
        ):
            cold_lines = picking.move_line_ids.filtered(
                lambda line: line.product_id.requires_cold_chain and line.quantity
            )
            cold_moves_without_lines = picking.move_ids.filtered(
                lambda move: move.product_id.requires_cold_chain and not move.move_line_ids
            )
            if cold_moves_without_lines:
                raise UserError(
                    _("Receipt blocked: open Detailed Operations and add a measured lot line for each refrigerated product.")
                )
            missing = cold_lines.filtered(lambda line: not line.temperature_recorded_at)
            if missing:
                names = ", ".join(missing.mapped("product_id.display_name"))
                raise UserError(
                    _("Receipt blocked: record a temperature for each refrigerated product first (%s).")
                    % names
                )
            rejected = cold_lines.filtered(lambda line: line.temperature_status == "quarantined")
            if rejected:
                lots = ", ".join(rejected.mapped("lot_id.name")) or _("the recorded batch")
                raise UserError(
                    _("Receipt blocked: batch %(lots)s is out of range and has been routed to Quarantine.")
                    % {"lots": lots}
                )
        return super().button_validate()
