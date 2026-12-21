from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError


class Booking(models.Model):
    _name = 'odeys.booking'
    _description = 'Workshop Booking Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'preferred_date, id desc'
    name = fields.Char('Customer Name', required=True)
    email = fields.Char(required=True)
    phone = fields.Char(required=True)
    registration = fields.Char('Vehicle Number', required=True)
    make_model = fields.Char('Make & Model')
    service = fields.Selection([('service', 'Routine Servicing'), ('hybrid', 'Hybrid / Battery'), ('mechanical', 'Mechanical Repair'), ('body', 'Auto Body / Paint'), ('detailing', 'Detailing')], required=True)
    preferred_date = fields.Date(required=True)
    confirmed_start = fields.Datetime('Confirmed Appointment', tracking=True)
    duration_hours = fields.Float(default=1)
    bay = fields.Char('Bay / Work Area')
    concern = fields.Text('Work Requested', required=True)
    state = fields.Selection([('new', 'New Request'), ('confirmed', 'Confirmed'), ('arrived', 'Checked In'), ('cancel', 'Cancelled')], default='new', required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    website_id = fields.Many2one('website')
    partner_id = fields.Many2one('res.partner', string='Matched Customer')
    vehicle_id = fields.Many2one('odeys.vehicle', string='Matched Vehicle')
    job_id = fields.Many2one('odeys.job', readonly=True, copy=False)

    @api.constrains('duration_hours')
    def _check_duration(self):
        if any(b.duration_hours <= 0 or b.duration_hours > 24 for b in self):
            raise ValidationError(_('Appointment duration must be between zero and 24 hours.'))

    def action_confirm(self):
        for booking in self:
            if not booking.confirmed_start:
                raise UserError(_('Set the confirmed appointment time first.'))
            if booking.state != 'new':
                raise UserError(_('Only new requests can be confirmed.'))
            booking.state = 'confirmed'

    def action_checkin(self):
        self.ensure_one()
        if self.job_id:
            return self.job_id._open('odeys.job', self.job_id)
        if self.state != 'confirmed':
            raise UserError(_('Confirm the appointment before checking in.'))
        if not self.partner_id or not self.vehicle_id:
            raise UserError(_('Select or create the customer and vehicle file before check-in.'))
        if self.vehicle_id.partner_id.commercial_partner_id != self.partner_id.commercial_partner_id:
            raise UserError(_('The selected vehicle belongs to another customer. Verify the vehicle file.'))
        self.env.cr.execute('SELECT id FROM odeys_booking WHERE id = %s FOR UPDATE', [self.id])
        self.invalidate_recordset(['job_id'])
        if not self.job_id:
            self.job_id = self.env['odeys.job'].create({'partner_id': self.partner_id.id, 'vehicle_id': self.vehicle_id.id,
                'company_id': self.company_id.id, 'job_type': self.service, 'bay': self.bay,
                'odometer_in': self.vehicle_id.latest_odometer, 'customer_concern': self.concern})
            self.state = 'arrived'
        return self.job_id._open('odeys.job', self.job_id)
