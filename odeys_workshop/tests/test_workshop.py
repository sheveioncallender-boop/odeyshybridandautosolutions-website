import base64

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.exceptions import UserError, ValidationError, AccessError


@tagged('post_install', '-at_install')
class WorkshopCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'QA Vehicle Owner'})
        cls.vehicle = cls.env['odeys.vehicle'].create({'registration': 'qa 100', 'partner_id': cls.partner.id,
                                                       'make': 'Toyota', 'model': 'Aqua'})
        cls.product = cls.env.ref('odeys_workshop.service_hybrid_0').product_variant_id

    def job(self):
        return self.env['odeys.job'].create({'partner_id': self.partner.id, 'vehicle_id': self.vehicle.id,
                                            'customer_concern': 'QA inspection', 'odometer_in': 1000})

    def estimated_job(self):
        job = self.job()
        job.action_estimate()
        self.env['sale.order.line'].create({'order_id': job.sale_order_id.id, 'product_id': self.product.id,
            'product_uom_qty': 1, 'price_unit': 350, 'tax_ids': [Command.clear()]})
        job.action_inspect()
        job.inspection_ids.write({'result': 'pass'})
        job.action_request_approval()
        job.approval_reference = 'QA approval'
        job.action_record_approval()
        return job

    def test_job_card_renders(self):
        job = self.env.ref('odeys_workshop.demo_job_2')
        html, _ = self.env['ir.actions.report']._render_qweb_html('odeys_workshop.report_job_card', job.ids)
        self.assertIn(b'DEMO003', html)
        self.assertIn(b'Vehicle Job Card', html)
        self.assertIn(b'Inspection', html)
        self.assertNotIn(b'2,020', html)

    def test_app_icon_supported(self):
        module = self.env['ir.module.module'].search([('name', '=', 'odeys_workshop')])
        self.assertTrue(module.icon_image)
        logo = base64.b64decode(self.env.company.logo)
        self.assertTrue(logo.startswith((b'\xff\xd8', b'\x89PNG')), 'PDF logo must use a wkhtmltopdf-supported format')

    def test_registration_normalized(self):
        self.assertEqual(self.vehicle.registration, 'QA100')

    def test_estimate_is_idempotent(self):
        job = self.job()
        job.action_estimate()
        order = job.sale_order_id
        job.action_estimate()
        self.assertEqual(job.sale_order_id, order)
        self.assertEqual(order.partner_id, self.partner)
        self.assertEqual(order.odeys_job_id, job)

    def test_inspection_required(self):
        job = self.job()
        job.action_inspect()
        with self.assertRaises(UserError):
            job.action_request_approval()

    def test_approval_required(self):
        job = self.estimated_job()
        job.write({'approved_at': False})
        with self.assertRaises(UserError):
            job.action_start()

    def test_estimate_edit_invalidates_approval(self):
        job = self.estimated_job()
        self.assertTrue(job.approved_at)
        job.sale_order_id.order_line.write({'price_unit': 400})
        self.assertFalse(job.approved_at)
        with self.assertRaises(UserError):
            job.action_start()

    def test_same_total_description_edit_invalidates_approval(self):
        job = self.estimated_job()
        job.sale_order_id.order_line.write({'name': 'Different work scope'})
        self.assertFalse(job.approved_at)

    def test_quality_gate(self):
        job = self.estimated_job()
        job.action_start()
        job.action_quality()
        with self.assertRaises(UserError):
            job.action_ready()
        job.quality_passed = True
        job.action_ready()
        with self.assertRaises(UserError):
            job.action_collect()
        job.write({'released_to': 'QA Owner', 'release_reference': 'QA signature'})
        job.action_collect()
        self.assertEqual(job.state, 'done')
        self.assertTrue(job.collection_date)

    def test_odometer_validation(self):
        job = self.job()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            job.odometer_out = 900

    def test_wrong_billing_path_blocked(self):
        job = self.estimated_job()
        job.billing_route = 'pos'
        with self.assertRaises(UserError):
            job.action_invoice()
        with self.assertRaises(UserError):
            job.sale_order_id._create_invoices()

    def test_cannot_skip_workflow(self):
        job = self.job()
        with self.assertRaises(UserError):
            job.state = 'done'

    def test_portal_cannot_read_internal_job(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'QA Portal', 'login': 'qa-portal@example.invalid',
            'partner_id': self.partner.id, 'group_ids': [Command.set([self.env.ref('base.group_portal').id])]})
        job = self.job()
        with self.assertRaises(AccessError):
            job.with_user(user).read(['internal_notes'])

    def test_seeded_services_and_jobs(self):
        self.assertEqual(self.env['product.template'].search_count([('odeys_service', '=', True)]), 24)
        self.assertTrue(self.env.ref('odeys_workshop.demo_job_0').is_demo)
        self.assertEqual(self.env.ref('odeys_workshop.demo_job_2').state, 'ready')
