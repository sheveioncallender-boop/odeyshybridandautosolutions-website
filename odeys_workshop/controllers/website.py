import base64
from datetime import timedelta
from odoo import fields, http
from odoo.http import request
from odoo.tools import email_normalize
from odoo.tools.mimetypes import guess_mimetype
from werkzeug.exceptions import NotFound


class WorkshopWebsite(http.Controller):
    @http.route(['/odeys', '/odeys/services'], type='http', auth='public', website=True, sitemap=True)
    def home(self, **kw):
        return request.render('odeys_workshop.home')

    @http.route('/odeys/book', type='http', auth='public', website=True, methods=['GET', 'POST'], sitemap=True)
    def book(self, **post):
        error = None
        values = {k: str(post.get(k, '')).strip()[:2000] for k in ['name', 'email', 'phone', 'registration', 'make_model', 'service', 'preferred_date', 'concern']}
        if request.httprequest.method == 'POST':
            if post.get('website_url'):
                return request.render('odeys_workshop.booking_done')
            try:
                day = fields.Date.to_date(values['preferred_date'])
            except (ValueError, TypeError):
                day = None
            if not all(values.get(k) for k in ['name', 'email', 'phone', 'registration', 'service', 'concern']):
                error = 'Please complete all required fields.'
            elif not email_normalize(values['email']):
                error = 'Please enter a valid email address.'
            elif values['service'] not in ('service', 'hybrid', 'mechanical', 'body', 'detailing'):
                error = 'Please select a service.'
            elif not day or day < fields.Date.today() or day > fields.Date.today() + timedelta(days=180):
                error = 'Please select a date within the next six months.'
            elif not post.get('consent'):
                error = 'Please confirm that we can contact you about your booking.'
            else:
                Booking = request.env['odeys.booking'].sudo()
                email = email_normalize(values['email'])
                recent = Booking.search_count([('email', '=', email), ('website_id', '=', request.website.id),
                    ('create_date', '>=', fields.Datetime.now() - timedelta(hours=1))])
                if recent >= 3:
                    error = 'We already have your requests. Please call us to make further changes.'
                else:
                    Booking.create(dict(values, email=email, preferred_date=day,
                                        company_id=request.website.company_id.id, website_id=request.website.id))
                    return request.render('odeys_workshop.booking_done')
        return request.render('odeys_workshop.booking', {'error': error, 'values': values, 'today': fields.Date.today().isoformat()})

    def _customer_jobs(self, job_id=None):
        # No portal/public ORM access to workshop records. Only a deliberately limited projection is exposed.
        domain = [('partner_id.commercial_partner_id', '=', request.env.user.partner_id.commercial_partner_id.id),
                  ('company_id', '=', request.website.company_id.id), ('customer_visible', '=', True)]
        if job_id is not None:
            domain.append(('id', '=', job_id))
        return request.env['odeys.job'].sudo().search(domain, order='date_in desc', limit=100)

    def _job(self, job_id):
        job = self._customer_jobs(job_id)
        if not job:
            raise NotFound()
        return job

    def _data(self, job):
        # Keep cost, staff notes, insurance policy details and unpublished photos out of the response.
        updates = job.update_ids.filtered('published')
        return {'id': job.id, 'name': job.name, 'vehicle': job.registration,
                'make_model': ' '.join([job.vehicle_id.make or '', job.vehicle_id.model or '']),
                'state': dict(job._fields['state'].selection)[job.state], 'state_key': job.state,
                'expected': fields.Datetime.to_string(job.promised_date) if job.promised_date else '',
                'updates': [{'id': u.id, 'title': u.name, 'body': u.body, 'date': fields.Datetime.to_string(u.date),
                             'photo': bool(u.photo)} for u in updates],
                'quote_url': '/my/orders/%s' % job.sale_order_id.id if job.sale_order_id else '',
                'next_service': fields.Date.to_string(job.next_service_date) if job.next_service_date else ''}

    @http.route('/my/garage', type='http', auth='user', website=True)
    def garage(self, **kw):
        return request.render('odeys_workshop.garage', {'jobs': [self._data(j) for j in self._customer_jobs()]})

    @http.route('/my/garage/<int:job_id>', type='http', auth='user', website=True)
    def track(self, job_id, **kw):
        return request.render('odeys_workshop.tracking', {'job': self._data(self._job(job_id))})

    @http.route('/my/garage/<int:job_id>/status', type='http', auth='user', website=True, methods=['GET'])
    def status(self, job_id, **kw):
        return request.make_json_response(self._data(self._job(job_id)), headers=[('Cache-Control', 'no-store')])

    @http.route('/my/garage/<int:job_id>/photo/<int:update_id>', type='http', auth='user', website=True)
    def photo(self, job_id, update_id, **kw):
        job = self._job(job_id)
        update = job.update_ids.filtered(lambda u: u.id == update_id and u.published)
        if not update or not update.photo:
            raise NotFound()
        image = base64.b64decode(update.photo)
        return request.make_response(image, headers=[('Content-Type', guess_mimetype(image)),
                                     ('Cache-Control', 'private, no-store'), ('X-Content-Type-Options', 'nosniff')])
