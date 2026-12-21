from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class Vehicle(models.Model):
    _name = 'odeys.vehicle'
    _description = 'Customer Vehicle'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'registration'
    _check_company_auto = True

    active = fields.Boolean(default=True)
    registration = fields.Char('Vehicle / Registration Number', required=True, index=True, tracking=True)
    partner_id = fields.Many2one('res.partner', 'Owner / Customer', required=True, tracking=True, check_company=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    make = fields.Char(required=True)
    model = fields.Char(required=True)
    year = fields.Integer('Model Year')
    vin = fields.Char('VIN / Chassis Number', index=True)
    engine_number = fields.Char()
    colour = fields.Char()
    paint_code = fields.Char()
    fuel_type = fields.Selection([('petrol', 'Petrol'), ('diesel', 'Diesel'), ('hybrid', 'Hybrid'), ('electric', 'Electric'), ('other', 'Other')], default='hybrid', required=True)
    transmission = fields.Selection([('automatic', 'Automatic'), ('manual', 'Manual'), ('cvt', 'CVT'), ('other', 'Other')])
    engine_capacity = fields.Char('Engine Capacity / Specification')
    odometer_unit = fields.Selection([('km', 'Kilometres'), ('mi', 'Miles')], default='km', required=True)
    latest_odometer = fields.Float(compute='_compute_history', string='Latest Recorded Odometer')
    job_ids = fields.One2many('odeys.job', 'vehicle_id', string='Service History')
    job_count = fields.Integer(compute='_compute_history')
    next_service_date = fields.Date()
    next_service_odometer = fields.Float()
    insurance_company = fields.Char()
    policy_number = fields.Char()
    insurance_expiry = fields.Date()
    registration_expiry = fields.Date()
    notes = fields.Text('Vehicle Notes')

    _registration_company_uniq = models.Constraint('unique(registration, company_id)', 'This registration already has a vehicle file in this company.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('registration'):
                vals['registration'] = ''.join(vals['registration'].upper().split())
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('registration'):
            vals['registration'] = ''.join(vals['registration'].upper().split())
        return super().write(vals)

    @api.depends('job_ids.odometer_in', 'job_ids.odometer_out', 'job_ids.state')
    def _compute_history(self):
        for rec in self:
            jobs = rec.job_ids.filtered(lambda j: j.state != 'cancel')
            rec.job_count = len(jobs)
            rec.latest_odometer = max([0] + jobs.mapped('odometer_in') + jobs.mapped('odometer_out'))

    @api.constrains('year', 'next_service_odometer')
    def _check_values(self):
        for rec in self:
            if rec.year and not 1900 <= rec.year <= fields.Date.today().year + 2:
                raise ValidationError(_('Enter a valid vehicle model year.'))
            if rec.next_service_odometer < 0:
                raise ValidationError(_('Odometer readings cannot be negative.'))

    def action_jobs(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Vehicle Service History'), 'res_model': 'odeys.job',
                'view_mode': 'list,form', 'domain': [('vehicle_id', '=', self.id)],
                'context': {'default_vehicle_id': self.id, 'default_partner_id': self.partner_id.id}}
