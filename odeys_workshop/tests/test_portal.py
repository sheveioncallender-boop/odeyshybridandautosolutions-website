from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class WorkshopPortalCase(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'QA Portal Owner', 'login': 'garage-qa@example.invalid',
            'password': 'isolated-ci-only',
            'group_ids': [Command.set([cls.env.ref('base.group_portal').id])],
        })
        cls.vehicle = cls.env['odeys.vehicle'].create({
            'registration': 'PORTALQA', 'partner_id': cls.owner.partner_id.id, 'make': 'Toyota', 'model': 'Aqua',
        })
        cls.job = cls.env['odeys.job'].create({
            'partner_id': cls.owner.partner_id.id, 'vehicle_id': cls.vehicle.id,
            'odometer_in': 1000, 'customer_concern': 'Portal QA', 'internal_notes': 'PRIVATE_STAFF_NOTE',
        })
        cls.env['odeys.update'].create({
            'job_id': cls.job.id, 'name': 'PUBLIC_PROGRESS', 'body': 'Inspection underway',
            'published': True,
        })
        cls.env['odeys.update'].create({
            'job_id': cls.job.id, 'name': 'PRIVATE_DRAFT', 'body': 'Staff only',
            'published': False,
        })

    def test_public_website_and_booking_render(self):
        for path in ('/odeys', '/odeys/book'):
            response = self.url_open(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn("Odey", response.text)

    def test_customer_projection_and_ownership(self):
        self.authenticate(self.owner.login, 'isolated-ci-only')
        account = self.url_open('/my/home')
        self.assertEqual(account.status_code, 200)
        self.assertIn('logo.webp', account.text)
        self.assertNotIn('+1 555-555-5556', account.text)
        self.assertNotIn('info@yourcompany.example.com', account.text)
        response = self.url_open('/my/garage/%s/status' % self.job.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['vehicle'], 'PORTALQA')
        self.assertIn('PUBLIC_PROGRESS', response.text)
        self.assertNotIn('PRIVATE_DRAFT', response.text)
        self.assertNotIn('PRIVATE_STAFF_NOTE', response.text)
        self.assertEqual(self.url_open('/my/garage/%s' % self.job.id).status_code, 200)
        other = self.env.ref('odeys_workshop.demo_job_0')
        self.assertEqual(self.url_open('/my/garage/%s/status' % other.id).status_code, 404)
        self.assertEqual(self.url_open('/my/garage/%s' % other.id).status_code, 404)

    def test_hidden_job_not_exposed(self):
        self.job.customer_visible = False
        self.authenticate(self.owner.login, 'isolated-ci-only')
        self.assertEqual(self.url_open('/my/garage/%s/status' % self.job.id).status_code, 404)
