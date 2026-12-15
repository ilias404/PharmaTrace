from datetime import timedelta

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo import fields


@tagged("post_install", "-at_install")
class TestPharmaTraceColdChain(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.company.id)], limit=1
        )
        if not cls.warehouse:
            cls.warehouse = cls.env["stock.warehouse"].create(
                {"name": "PharmaTrace Test Warehouse", "code": "PTT", "company_id": cls.company.id}
            )

        def ensure_location(name, parent):
            location = cls.env["stock.location"].search(
                [("name", "=", name), ("company_id", "=", cls.company.id)], limit=1
            )
            values = {
                "name": name,
                "usage": "internal",
                "location_id": parent.id,
                "company_id": cls.company.id,
            }
            if location:
                location.write(values)
            else:
                location = cls.env["stock.location"].create(values)
            return location

        cls.cold_location = ensure_location("Chambre froide", cls.warehouse.lot_stock_id)
        cls.quarantine = ensure_location("Quarantaine", cls.warehouse.view_location_id)
        cls.incoming_type = cls.env["stock.picking.type"].search(
            [
                ("code", "=", "incoming"),
                ("warehouse_id", "=", cls.warehouse.id),
            ],
            limit=1,
        )
        cls.supplier_location = cls.incoming_type.default_location_src_id
        cls.vendor = cls.env["res.partner"].create(
            {"name": "Cold Chain Test Supplier", "supplier_rank": 1}
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Cold Chain Test Insulin",
                "type": "consu",
                "is_storable": True,
                "tracking": "lot",
                "requires_cold_chain": True,
                "cold_chain_min_temp": 2.0,
                "cold_chain_max_temp": 8.0,
                "purchase_ok": True,
                "sale_ok": True,
                "use_expiration_date": True,
                "expiration_time": 365,
                "alert_time": 90,
            }
        )

    def _new_receipt(self, lot_name, temperature=None, existing_lot=True):
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.incoming_type.id,
                "partner_id": self.vendor.id,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.cold_location.id,
                "company_id": self.company.id,
            }
        )
        move = self.env["stock.move"].create(
            {
                "product_id": self.product.id,
                "description_picking": self.product.display_name,
                "product_uom_qty": 1.0,
                "product_uom": self.product.uom_id.id,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.cold_location.id,
                "company_id": self.company.id,
                "picking_id": picking.id,
            }
        )
        picking.action_confirm()
        lot = self.env["stock.lot"]
        if existing_lot:
            lot = lot.create(
                {
                    "name": lot_name,
                    "product_id": self.product.id,
                    "company_id": self.company.id,
                }
            )
        line_values = {
            "picking_id": picking.id,
            "move_id": move.id,
            "product_id": self.product.id,
            "product_uom_id": self.product.uom_id.id,
            "quantity": 1.0,
            "picked": True,
            "location_id": self.supplier_location.id,
            "location_dest_id": self.cold_location.id,
            "company_id": self.company.id,
        }
        if lot:
            line_values["lot_id"] = lot.id
        else:
            line_values["lot_name"] = lot_name
        if temperature is not None:
            line_values["measured_temperature"] = temperature
        line = move.move_line_ids[:1]
        if line:
            line.write(line_values)
        else:
            line = self.env["stock.move.line"].create(line_values)
        return picking, line, lot

    def test_out_of_range_receipt_is_quarantined_and_blocked(self):
        picking, line, lot = self._new_receipt("TEST-INS-12C", 12.0)

        self.assertEqual(line.location_dest_id, self.quarantine)
        self.assertEqual(lot.cold_chain_status, "quarantined")
        audit = self.env["pharmatrace.temperature.log"].search(
            [("move_line_id", "=", line.id)], limit=1
        )
        self.assertTrue(audit)
        self.assertFalse(audit.compliant)
        self.assertEqual(audit.temperature, 12.0)

        with self.assertRaises(UserError) as error:
            picking.button_validate()
        self.assertRegex(str(error.exception).lower(), r"blocked|bloqué")
        self.assertFalse(
            self.env["stock.quant"].search_count(
                [("product_id", "=", self.product.id), ("lot_id", "=", lot.id), ("location_id", "=", self.quarantine.id)]
            )
        )

        picking.action_validate_to_quarantine()
        self.assertEqual(picking.state, "done")
        quarantine_quant = self.env["stock.quant"].search(
            [("product_id", "=", self.product.id), ("lot_id", "=", lot.id), ("location_id", "=", self.quarantine.id)]
        )
        self.assertEqual(sum(quarantine_quant.mapped("quantity")), 1.0)
        alert = self.env["pharmatrace.logistics.alert"].search(
            [("alert_type", "=", "cold_chain"), ("source_model", "=", "stock.lot"), ("source_res_id", "=", lot.id)]
        )
        self.assertEqual(len(alert), 1)
        self.assertEqual(alert.severity, "high")
        self.assertTrue(alert.activity_ids)

    def test_temperature_correction_never_releases_a_rejected_lot(self):
        picking, line, lot = self._new_receipt("TEST-INS-CORRECTION", 12.0)
        line.write({"measured_temperature": 5.0})
        self.assertEqual(line.temperature_status, "quarantined")
        self.assertEqual(line.location_dest_id, self.quarantine)
        self.assertEqual(lot.cold_chain_status, "quarantined")
        self.assertEqual(
            self.env["pharmatrace.temperature.log"].search_count(
                [("move_line_id", "=", line.id)]
            ),
            2,
        )
        self.assertEqual(
            self.env["pharmatrace.logistics.alert"].search_count(
                [("alert_type", "=", "cold_chain"), ("source_model", "=", "stock.lot"), ("source_res_id", "=", lot.id)]
            ),
            1,
        )
        with self.assertRaises(UserError):
            picking.button_validate()
        picking.action_validate_to_quarantine()
        self.assertEqual(picking.state, "done")

    def test_quarantine_stock_cannot_be_reserved_or_delivered(self):
        lot = self.env["stock.lot"].create(
            {"name": "TEST-INS-QUARANTINE-STOCK", "product_id": self.product.id, "company_id": self.company.id}
        )
        lot.sudo().write({"cold_chain_status": "quarantined"})
        quant = self.env["stock.quant"].create(
            {
                "product_id": self.product.id,
                "location_id": self.quarantine.id,
                "lot_id": lot.id,
                "inventory_quantity": 1.0,
                "company_id": self.company.id,
            }
        )
        quant.action_apply_inventory()
        customer = self.env["res.partner"].create({"name": "Quarantine Test Clinic", "customer_rank": 1})
        order = self.env["sale.order"].create({"partner_id": customer.id, "company_id": self.company.id})
        self.env["sale.order.line"].create(
            {
                "order_id": order.id,
                "name": self.product.display_name,
                "product_id": self.product.id,
                "product_uom_id": self.product.uom_id.id,
                "product_uom_qty": 1.0,
                "price_unit": 1.0,
            }
        )
        order.action_confirm()
        delivery = order.picking_ids.filtered(lambda picking: picking.picking_type_code == "outgoing")[:1]
        delivery.action_assign()
        self.assertFalse(delivery.move_line_ids.filtered(lambda move_line: move_line.lot_id == lot))

        move = delivery.move_ids[:1]
        forced_line = self.env["stock.move.line"].create(
            {
                "picking_id": delivery.id,
                "move_id": move.id,
                "product_id": self.product.id,
                "product_uom_id": self.product.uom_id.id,
                "quantity": 1.0,
                "picked": True,
                "location_id": self.quarantine.id,
                "location_dest_id": delivery.location_dest_id.id,
                "lot_id": lot.id,
                "company_id": self.company.id,
            }
        )
        self.assertTrue(forced_line)
        with self.assertRaises(UserError):
            delivery.button_validate()

    def test_missing_measurement_blocks_receipt(self):
        picking, line, _lot = self._new_receipt("TEST-INS-NO-TEMP")

        with self.assertRaises(UserError) as error:
            picking.button_validate()
        self.assertRegex(str(error.exception).lower(), r"temperature|température")
        self.assertFalse(
            self.env["pharmatrace.temperature.log"].search_count(
                [("move_line_id", "=", line.id)]
            )
        )

    def test_temperature_entry_creates_and_quarantines_new_lot(self):
        picking, line, _lot = self._new_receipt("TEST-INS-NEW-12C", 12.0, existing_lot=False)

        self.assertTrue(line.lot_id)
        self.assertEqual(line.lot_id.name, "TEST-INS-NEW-12C")
        self.assertEqual(line.lot_id.cold_chain_status, "quarantined")
        self.assertEqual(line.location_dest_id, self.quarantine)
        with self.assertRaises(UserError):
            picking.button_validate()
        with self.assertRaises(UserError):
            picking.with_context(pharmatrace_allow_quarantine_receipt=True).button_validate()

    def test_compliant_reading_is_audited_and_allows_receipt(self):
        picking, line, lot = self._new_receipt("TEST-INS-5C", 5.0)

        self.assertEqual(line.temperature_status, "compliant")
        self.assertEqual(lot.cold_chain_status, "compliant")
        audit = self.env["pharmatrace.temperature.log"].search(
            [("move_line_id", "=", line.id)], limit=1
        )
        self.assertTrue(audit.compliant)
        self.assertTrue(audit.recorded_at)
        self.assertEqual(audit.user_id, self.env.user)
        self.assertEqual(line.temperature_user_id, self.env.user)
        self.assertTrue(line.temperature_recorded_at)
        self.assertEqual(lot.last_temp_user_id, self.env.user)
        self.assertTrue(lot.last_temp_recorded_at)
        picking.button_validate()
        self.assertEqual(picking.state, "done")

    def test_alert_cron_creates_one_alert_and_activity_per_source(self):
        orderpoint = self.env["stock.warehouse.orderpoint"].search(
            [("company_id", "=", self.company.id)], limit=1
        )
        if not orderpoint:
            orderpoint = self.env["stock.warehouse.orderpoint"].create(
                {
                    "product_id": self.product.id,
                    "location_id": self.warehouse.lot_stock_id.id,
                    "warehouse_id": self.warehouse.id,
                    "company_id": self.company.id,
                    "product_min_qty": 1000.0,
                    "product_max_qty": 2000.0,
                    "trigger": "auto",
                }
            )
        orderpoint.write(
            {
                "product_min_qty": orderpoint.qty_forecast + 1000.0,
                "product_max_qty": orderpoint.qty_forecast + 2000.0,
            }
        )

        alert_model = self.env["pharmatrace.logistics.alert"]
        alert_model._cron_check_logistics_alerts()
        domain = [
            ("alert_type", "=", "low_stock"),
            ("source_model", "=", "stock.warehouse.orderpoint"),
            ("source_res_id", "=", orderpoint.id),
            ("company_id", "=", self.company.id),
            ("active", "=", True),
        ]
        alerts = alert_model.search(domain)
        self.assertEqual(len(alerts), 1)
        activity_domain = [
            ("res_model_id", "=", self.env["ir.model"]._get_id("pharmatrace.logistics.alert")),
            ("res_id", "=", alerts.id),
            ("summary", "=", "Review logistics alert"),
        ]
        self.assertEqual(self.env["mail.activity"].search_count(activity_domain), 1)

        alert_model._cron_check_logistics_alerts()
        self.assertEqual(alert_model.search_count(domain), 1)
        self.assertEqual(self.env["mail.activity"].search_count(activity_domain), 1)

    def test_alert_cron_detects_late_receipt_and_expiring_stock(self):
        scheduled_date = fields.Datetime.now() - timedelta(days=3)
        late_picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.incoming_type.id,
                "partner_id": self.vendor.id,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.cold_location.id,
                "scheduled_date": scheduled_date,
                "company_id": self.company.id,
            }
        )
        product = self.product.with_context(active_test=False)
        expiring_lot = self.env["stock.lot"].create(
            {
                "name": "TEST-INS-EXPIRING",
                "product_id": product.id,
                "company_id": self.company.id,
                "expiration_date": fields.Datetime.now() + timedelta(days=45),
            }
        )
        quant = self.env["stock.quant"].create(
            {
                "product_id": product.id,
                "location_id": self.cold_location.id,
                "lot_id": expiring_lot.id,
                "inventory_quantity": 1.0,
                "company_id": self.company.id,
            }
        )
        quant.action_apply_inventory()

        alert_model = self.env["pharmatrace.logistics.alert"]
        alert_model._cron_check_logistics_alerts()
        late_alert = alert_model.search(
            [
                ("alert_type", "=", "late_receipt"),
                ("source_model", "=", "stock.picking"),
                ("source_res_id", "=", late_picking.id),
                ("active", "=", True),
            ],
            limit=1,
        )
        expiry_alert = alert_model.search(
            [
                ("alert_type", "=", "expiration"),
                ("source_model", "=", "stock.lot"),
                ("source_res_id", "=", expiring_lot.id),
                ("active", "=", True),
            ],
            limit=1,
        )
        self.assertTrue(late_alert)
        self.assertTrue(expiry_alert)
        self.assertTrue(late_alert.activity_ids)
        self.assertTrue(expiry_alert.activity_ids)

    def test_kpi_cron_creates_daily_snapshot_with_targets(self):
        snapshot = self.env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot()

        self.assertEqual(snapshot.snapshot_date, fields.Date.today())
        self.assertEqual(snapshot.stockout_target, 2.0)
        self.assertEqual(snapshot.service_target, 95.0)
        self.assertEqual(snapshot.avg_delivery_target_hours, 24.0)
        self.assertEqual(snapshot.otif_target, 95.0)
        self.assertEqual(snapshot.cold_chain_target, 100.0)

    def test_sales_confirmation_marks_stockout_for_kpi(self):
        customer = self.env["res.partner"].create(
            {"name": "Stockout KPI Test Clinic", "customer_rank": 1}
        )
        order = self.env["sale.order"].create(
            {"partner_id": customer.id, "company_id": self.company.id}
        )
        line = self.env["sale.order.line"].create(
            {
                "order_id": order.id,
                "name": self.product.display_name,
                "product_id": self.product.id,
                "product_uom_id": self.product.uom_id.id,
                "product_uom_qty": 1000.0,
                "price_unit": self.product.list_price,
            }
        )

        order.action_confirm()
        self.assertTrue(line.pharmatrace_stockout)
        snapshot = self.env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot()
        self.assertGreaterEqual(snapshot.stockout_lines, 1)
        self.assertGreater(snapshot.stockout_rate, 0.0)

    def test_orderpoint_generates_supplier_request_for_replenishment(self):
        buy_route = self.env.ref("purchase_stock.route_warehouse0_buy")
        self.product.product_tmpl_id.write({"route_ids": [(4, buy_route.id)]})
        self.env["product.supplierinfo"].create(
            {
                "product_tmpl_id": self.product.product_tmpl_id.id,
                "partner_id": self.vendor.id,
                "min_qty": 1.0,
                "price": 10.0,
                "company_id": self.company.id,
                "currency_id": self.company.currency_id.id,
            }
        )
        orderpoint = self.env["stock.warehouse.orderpoint"].create(
            {
                "product_id": self.product.id,
                "location_id": self.warehouse.lot_stock_id.id,
                "warehouse_id": self.warehouse.id,
                "company_id": self.company.id,
                "product_min_qty": 10.0,
                "product_max_qty": 30.0,
                "trigger": "auto",
            }
        )

        orderpoint.action_replenish(force_to_max=True)

        requests = self.env["purchase.order"].search(
            [("partner_id", "=", self.vendor.id)]
        )
        matching_lines = requests.order_line.filtered(
            lambda line: line.product_id == self.product
        )
        self.assertEqual(len(requests), 1)
        self.assertEqual(len(matching_lines), 1)
        self.assertEqual(matching_lines.product_qty, 30.0)

    def test_demo_purchase_to_customer_lot_traceability(self):
        before = self.env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot()
        before_sensitive, before_compliant = before.sensitive_receipts, before.compliant_receipts
        fefo = self.env.ref("product_expiry.removal_fefo")
        self.cold_location.removal_strategy_id = fefo
        self.warehouse.lot_stock_id.removal_strategy_id = fefo
        opening_lot = self.env["stock.lot"].create(
            {
                "name": "E2E-INS-OPENING",
                "product_id": self.product.id,
                "company_id": self.company.id,
                "expiration_date": fields.Datetime.to_datetime("2027-06-30 12:00:00"),
            }
        )
        opening_quant = self.env["stock.quant"].create(
            {
                "product_id": self.product.id,
                "location_id": self.cold_location.id,
                "lot_id": opening_lot.id,
                "inventory_quantity": 36.0,
                "company_id": self.company.id,
            }
        )
        opening_quant.action_apply_inventory()
        orderpoint = self.env["stock.warehouse.orderpoint"].create(
            {
                "product_id": self.product.id,
                "location_id": self.warehouse.lot_stock_id.id,
                "warehouse_id": self.warehouse.id,
                "company_id": self.company.id,
                "product_min_qty": 25.0,
                "product_max_qty": 80.0,
                "trigger": "auto",
            }
        )

        customer = self.env["res.partner"].create(
            {"name": "Nador E2E Clinic", "customer_rank": 1}
        )
        order = self.env["sale.order"].create(
            {
                "partner_id": customer.id,
                "company_id": self.company.id,
                "commitment_date": fields.Datetime.now() + timedelta(days=5),
            }
        )
        sale_line = self.env["sale.order.line"].create(
            {
                "order_id": order.id,
                "name": self.product.display_name,
                "product_id": self.product.id,
                "product_uom_id": self.product.uom_id.id,
                "product_uom_qty": 40.0,
                "price_unit": self.product.list_price,
            }
        )
        order.action_confirm()
        self.assertTrue(sale_line.pharmatrace_stockout)
        self.assertLess(orderpoint.qty_forecast, orderpoint.product_min_qty)

        def create_po_receipt(lot_name, temperature, expiry, quantity=20.0):
            purchase = self.env["purchase.order"].create(
                {
                    "partner_id": self.vendor.id,
                    "company_id": self.company.id,
                    "picking_type_id": self.incoming_type.id,
                }
            )
            self.env["purchase.order.line"].create(
                {
                    "order_id": purchase.id,
                    "name": self.product.display_name,
                    "product_id": self.product.id,
                    "product_qty": quantity,
                    "product_uom_id": self.product.uom_id.id,
                    "price_unit": self.product.standard_price,
                    "date_planned": fields.Datetime.now() + timedelta(days=1),
                }
            )
            purchase.button_confirm()
            picking = purchase.picking_ids.filtered(
                lambda record: record.picking_type_code == "incoming"
            )[:1]
            self.assertTrue(picking)
            move = picking.move_ids[:1]
            line = move.move_line_ids[:1]
            values = {
                "picking_id": picking.id,
                "move_id": move.id,
                "product_id": self.product.id,
                "product_uom_id": self.product.uom_id.id,
                "quantity": quantity,
                "picked": True,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.cold_location.id,
                "company_id": self.company.id,
                "lot_name": lot_name,
                "expiration_date": fields.Datetime.to_datetime(f"{expiry} 12:00:00"),
                "measured_temperature": temperature,
            }
            if line:
                line.write(values)
            else:
                line = self.env["stock.move.line"].create(values)
            return picking, line

        rejected_picking, rejected_line = create_po_receipt(
            "E2E-INS-12C", 12.0, "2027-05-15"
        )
        rejected_lot = rejected_line.lot_id
        self.assertEqual(rejected_lot.cold_chain_status, "quarantined")
        self.assertEqual(rejected_line.location_dest_id, self.quarantine)
        with self.assertRaises(UserError):
            rejected_picking.button_validate()

        compliant_picking, compliant_line = create_po_receipt(
            "E2E-INS-5C", 5.0, "2027-04-15", quantity=40.0
        )
        compliant_lot = compliant_line.lot_id
        compliant_picking.button_validate()
        self.assertEqual(compliant_picking.state, "done")
        self.assertEqual(compliant_lot.cold_chain_status, "compliant")

        delivery = order.picking_ids.filtered(
            lambda record: record.picking_type_code == "outgoing"
        )[:1]
        delivery.do_unreserve()
        delivery.action_assign()
        self.assertIn(compliant_lot, delivery.move_line_ids.mapped("lot_id"))
        delivery.move_line_ids.write({"picked": True})
        delivery.button_validate()
        self.assertEqual(delivery.state, "done")
        self.assertGreaterEqual(compliant_lot.delivery_count, 1)
        self.assertTrue(compliant_lot.delivery_ids.filtered(lambda record: record.id == delivery.id))

        snapshot = self.env["pharmatrace.kpi.snapshot"].sudo()._cron_update_snapshot()
        self.assertEqual(snapshot.sensitive_receipts, before_sensitive + 2)
        self.assertEqual(snapshot.compliant_receipts, before_compliant + 1)
