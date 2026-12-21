import base64
import json
from datetime import timedelta
from odoo import fields, Command
from odoo.tools import file_open

MODULE = 'odeys_workshop'
SNAPSHOT = MODULE + '.setup_snapshot'


def _remember(env, key, record):
    env['ir.model.data'].create({'module': MODULE, 'name': key, 'model': record._name, 'res_id': record.id, 'noupdate': True})
    return record


def post_init_hook(env):
    params = env['ir.config_parameter'].sudo()
    if params.get_param(SNAPSHOT):
        return
    site = env.ref('website.default_website')
    company = site.company_id
    with file_open(MODULE + '/static/description/icon.jpg', 'rb') as f:
        logo = base64.b64encode(f.read())
    old = {'website_id': site.id, 'homepage_url': site.homepage_url or False,
           'name': site.name, 'logo': site.logo.decode() if isinstance(site.logo, bytes) else site.logo or False}
    site.write({'name': "Odey's Hybrid & Auto Solutions Ltd", 'homepage_url': '/odeys', 'logo': logo, 'odeys_brand': True})
    for i, (name, url) in enumerate([('Services', '/odeys#services'), ('Book a Service', '/odeys/book'), ('My Garage', '/my/garage')]):
        menu = env['website.menu'].create({'name': name, 'url': url, 'website_id': site.id,
                                           'parent_id': site.menu_id.id, 'sequence': 20 + i})
        _remember(env, 'website_menu_%s' % i, menu)
    # The named demo company is configured without touching another company's identity.
    if company.name in ('My Company', "Odey's Hybrid & Auto Solutions Ltd", "Odey's Hybrid and Auto Solutions"):
        company.write({'name': "Odey's Hybrid & Auto Solutions Ltd", 'logo': logo,
                       'phone': '+1 868 743-3228', 'email': 'Odellwattie@gmail.com',
                       'street': '90 Findhorn Road, Cocoyea', 'city': 'San Fernando',
                       'country_id': env.ref('base.tt').id})
    _refresh_brand(env)
    _seed_demo(env['res.company'].with_company(company).env)
    params.set_param(SNAPSHOT, json.dumps(old))


def _seed_demo(env):
    demo_env = env(context=dict(env.context, tracking_disable=True, mail_create_nosubscribe=True))
    technician = env.ref('base.user_admin')
    cases = [
        ('Alex — DEMO Customer', 'DEMO001', 'Toyota', 'Aqua', 'hybrid', 86420, ['service_hybrid_0', 'service_hybrid_1'], 'inspection', 'pos'),
        ('Jordan — DEMO Customer', 'DEMO002', 'Honda', 'Fit', 'mechanical', 112500, ['service_mechanical_4'], 'repair', 'invoice'),
        ('Taylor — DEMO Customer', 'DEMO003', 'Toyota', 'Corolla', 'detailing', 52200, ['service_detailing_0', 'service_detailing_2'], 'ready', 'pos'),
    ]
    for i, (name, plate, make, model, kind, odo, products, target, route) in enumerate(cases):
        partner = _remember(env, 'demo_customer_%s' % i, demo_env['res.partner'].create({'name': name, 'comment': 'Fictional demonstration customer. No external messages.'}))
        vehicle = _remember(env, 'demo_vehicle_%s' % i, demo_env['odeys.vehicle'].create({'registration': plate,
            'partner_id': partner.id, 'make': make, 'model': model, 'year': 2018+i,
            'fuel_type': 'hybrid' if i == 0 else 'petrol', 'colour': ['Silver','Blue','White'][i],
            'transmission': 'automatic', 'company_id': env.company.id}))
        job = _remember(env, 'demo_job_%s' % i, demo_env['odeys.job'].create({'partner_id': partner.id,
            'vehicle_id': vehicle.id, 'company_id': env.company.id, 'job_type': kind, 'odometer_in': odo,
            'customer_concern': ['DEMO: Hybrid warning light and battery performance check.', 'DEMO: Inspect and service front brakes.', 'DEMO: Exterior and interior detailing.'][i],
            'is_demo': True, 'technician_id': technician.id, 'billing_route': route, 'fuel_level': 'half',
            'promised_date': fields.Datetime.now()+timedelta(days=1), 'bay': 'Bay %s' % (i+1)}))
        job.action_estimate()
        for xmlid in products:
            product = env.ref(MODULE+'.'+xmlid).product_variant_id
            demo_env['sale.order.line'].create({'order_id': job.sale_order_id.id, 'product_id': product.id,
                'product_uom_qty': 1, 'price_unit': product.lst_price,
                'tax_ids': [Command.clear()]})
        job.action_inspect()
        if target != 'inspection':
            job.inspection_ids.write({'result': 'pass', 'notes': 'Fictional demonstration finding.'})
            job.action_request_approval()
            job.approval_reference = 'DEMO approval — sample only'
            job.action_record_approval()
            job.action_start()
            job.task_ids = [Command.create({'name': 'Complete approved service', 'technician_id': technician.id, 'state': 'done' if target == 'ready' else 'doing'})]
            if target == 'ready':
                job.quality_passed = True
                job.road_test_notes = 'DEMO: final presentation and service checks complete.'
                job.action_quality()
                job.action_ready()
        demo_env['odeys.update'].create({'job_id': job.id, 'name': 'Vehicle checked in',
            'body': 'DEMO: Your vehicle has arrived at the workshop. We will share progress here.', 'published': True})
    _remember(env, 'demo_booking', demo_env['odeys.booking'].create({'name': 'Morgan — DEMO Booking',
        'email': 'demo@example.invalid', 'phone': 'DEMO — no phone', 'registration': 'DEMO004',
        'make_model': 'Nissan Note', 'service': 'body', 'preferred_date': fields.Date.today()+timedelta(days=2),
        'concern': 'DEMO: Assess a dent and paintwork on the left front door.', 'company_id': env.company.id}))


def uninstall_hook(env):
    params = env['ir.config_parameter'].sudo()
    raw = params.get_param(SNAPSHOT)
    if raw:
        old = json.loads(raw)
        site = env['website'].browse(old['website_id']).exists()
        if site and site.homepage_url == '/odeys':
            site.write({'homepage_url': old['homepage_url'], 'name': old['name'], 'logo': old['logo'], 'odeys_brand': False})
        params.search([('key', '=', SNAPSHOT)]).unlink()


def _refresh_brand(env):
    """Apply the supplied official logo to this branded company's presentation."""
    site = env.ref('website.default_website')
    if not site.odeys_brand:
        return
    with file_open(MODULE + '/static/description/icon.jpg', 'rb') as source:
        logo = base64.b64encode(source.read())
    site.write({'logo': logo, 'favicon': logo})
    company = site.company_id
    company.write({'logo': logo, 'primary_color': '#087eac', 'secondary_color': '#0c2130'})
    if company.currency_id.name == 'TTD':
        company.currency_id.write({'symbol': 'TTD$', 'position': 'before'})
    env['pos.config'].search([('company_id', '=', company.id)]).write({
        'receipt_footer': "Thank you for choosing Odey's.\nKeep this receipt with your service record.\nTrack progress in My Garage on our website.\nDEMO - sample services and prices\nDeveloped by Spxcorp Limited.",
    })
    for key in ('demo_job_0', 'demo_job_1', 'demo_job_2'):
        job = env.ref(MODULE + '.' + key, raise_if_not_found=False)
        if job and job.technician_id == env.ref('base.user_root'):
            job.technician_id = env.ref('base.user_admin')
            job.task_ids.write({'technician_id': env.ref('base.user_admin').id})
