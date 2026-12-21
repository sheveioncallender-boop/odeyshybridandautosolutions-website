from datetime import timedelta
from odoo import api, fields, models, Command, _
from odoo.exceptions import UserError, ValidationError

STATES = [('new', 'Checked In'), ('inspection', 'Inspection'), ('approval', 'Awaiting Approval'),
          ('parts', 'Waiting for Parts'), ('repair', 'Work in Progress'), ('quality', 'Quality Check'),
          ('ready', 'Ready for Collection'), ('done', 'Collected'), ('cancel', 'Cancelled')]


class Job(models.Model):
    _name = 'odeys.job'
    _description = 'Workshop Job Card'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, date_in desc, id desc'
    _check_company_auto = True

    name = fields.Char(default='New', required=True, readonly=True, copy=False, index=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', 'Customer / Bill To', required=True, check_company=True, tracking=True)
    vehicle_id = fields.Many2one('odeys.vehicle', required=True, check_company=True, tracking=True)
    registration = fields.Char(related='vehicle_id.registration', store=True)
    state = fields.Selection(STATES, default='new', required=True, tracking=True, copy=False, index=True)
    priority = fields.Selection([('0', 'Normal'), ('1', 'Urgent')], default='0')
    job_type = fields.Selection([('mechanical', 'Mechanical Repair'), ('hybrid', 'Hybrid / Electrical'),
                                 ('body', 'Auto Body / Paint'), ('detailing', 'Detailing'), ('service', 'Routine Service')], default='service', required=True)
    date_in = fields.Datetime(default=fields.Datetime.now, required=True)
    promised_date = fields.Datetime('Expected Completion', tracking=True)
    collection_date = fields.Datetime(readonly=True, copy=False)
    technician_id = fields.Many2one('res.users', check_company=True, tracking=True)
    bay = fields.Char('Bay / Work Area')
    odometer_in = fields.Float('Odometer In', required=True)
    odometer_out = fields.Float('Odometer Out')
    odometer_unit = fields.Selection(related='vehicle_id.odometer_unit')
    fuel_level = fields.Selection([('empty', 'Empty'), ('quarter', '¼'), ('half', '½'), ('threequarter', '¾'), ('full', 'Full')])
    keys_received = fields.Integer(default=1)
    belongings = fields.Text('Customer Belongings / Accessories')
    customer_concern = fields.Text('Customer Complaint / Requested Work', required=True)
    diagnosis = fields.Text('Diagnosis & Fault Codes')
    pre_existing_damage = fields.Text('Pre-existing Damage / Body Condition')
    paint_code = fields.Char('Paint Code / Colour Match')
    claim_number = fields.Char('Insurance Claim Number')
    insurer_id = fields.Many2one('res.partner', 'Insurer', check_company=True)
    excess_amount = fields.Monetary('Customer Excess (Reference Only)')
    battery_health = fields.Float('Hybrid Battery Health (%)')
    battery_serial = fields.Char('Battery Serial / Pack ID')
    warranty_terms = fields.Text('Warranty / Workmanship Terms')
    warranty_until = fields.Date()
    next_service_date = fields.Date()
    next_service_odometer = fields.Float()
    internal_notes = fields.Text()
    inspection_template_id = fields.Many2one('odeys.inspection.template', string='Inspection Checklist')
    inspection_ids = fields.One2many('odeys.inspection.line', 'job_id', copy=True)
    task_ids = fields.One2many('odeys.task', 'job_id', copy=True)
    update_ids = fields.One2many('odeys.update', 'job_id', copy=False)
    time_ids = fields.One2many('odeys.time', 'job_id', copy=False)
    hours_spent = fields.Float(compute='_compute_hours')
    sale_order_id = fields.Many2one('sale.order', readonly=True, copy=False, check_company=True)
    amount_total = fields.Monetary(related='sale_order_id.amount_total', string='Estimate Total')
    approval_reference = fields.Char('Customer Approval Reference', tracking=True, copy=False,
                                     help='Record how and when the customer approved the current estimate, e.g. signed job card or telephone approval.')
    approved_amount = fields.Monetary(readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    approved_by = fields.Char(readonly=True, copy=False)
    billing_route = fields.Selection([('invoice', 'Back-office Invoice'), ('pos', 'POS Settlement')], default='invoice', required=True, tracking=True)
    quality_passed = fields.Boolean('Final Quality Check Passed', tracking=True)
    road_test_notes = fields.Text('Road Test / Final Check Notes')
    released_to = fields.Char('Collected By')
    release_reference = fields.Char('Handover / Signature Reference')
    customer_visible = fields.Boolean('Show in Customer Portal', default=True)
    is_demo = fields.Boolean(default=False, readonly=True)
    invoice_ids = fields.One2many('account.move', 'odeys_job_id', string='Job Invoices')
    invoice_count = fields.Integer(compute='_compute_links')
    picking_count = fields.Integer(compute='_compute_links')
    pos_count = fields.Integer(compute='_compute_links')
    purchase_ids = fields.One2many('purchase.order', 'odeys_job_id')
    purchase_count = fields.Integer(compute='_compute_links')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('odeys.job') or 'New'
        return super().create(vals_list)

    @api.onchange('vehicle_id')
    def _onchange_vehicle(self):
        if self.vehicle_id:
            self.partner_id = self.vehicle_id.partner_id
            self.odometer_in = self.vehicle_id.latest_odometer
            self.paint_code = self.vehicle_id.paint_code

    @api.depends('time_ids.hours')
    def _compute_hours(self):
        for job in self:
            job.hours_spent = sum(job.time_ids.mapped('hours'))

    @api.depends('invoice_ids', 'sale_order_id.invoice_ids', 'sale_order_id.picking_ids', 'sale_order_id.pos_order_line_ids', 'purchase_ids')
    def _compute_links(self):
        for job in self:
            job.invoice_count = len(job.invoice_ids | job.sale_order_id.invoice_ids)
            job.picking_count = len(job.sale_order_id.picking_ids)
            job.pos_count = len(job.sale_order_id.sudo().pos_order_line_ids.order_id)
            job.purchase_count = len(job.purchase_ids)

    @api.constrains('odometer_in', 'odometer_out', 'keys_received', 'battery_health', 'date_in', 'promised_date')
    def _check_values(self):
        for job in self:
            if job.odometer_in < 0 or job.odometer_out < 0 or job.keys_received < 0:
                raise ValidationError(_('Odometer readings and key quantities cannot be negative.'))
            if job.odometer_out and job.odometer_out < job.odometer_in:
                raise ValidationError(_('Odometer Out cannot be lower than Odometer In.'))
            if not 0 <= job.battery_health <= 100:
                raise ValidationError(_('Battery health must be between 0 and 100%.'))
            if job.promised_date and job.promised_date < job.date_in:
                raise ValidationError(_('Expected completion cannot be before check-in.'))

    def write(self, vals):
        if {'vehicle_id', 'partner_id', 'company_id'} & vals.keys():
            for job in self:
                if job.sale_order_id and any(vals.get(k, job[k].id) != job[k].id for k in ('vehicle_id', 'partner_id', 'company_id')):
                    raise UserError(_('A job with an estimate cannot change customer, vehicle or company. Create a new job.'))
        if 'billing_route' in vals:
            for job in self:
                if job.sale_order_id and (job.sale_order_id.state == 'sale' or job.sale_order_id.invoice_ids or job.sale_order_id.sudo().pos_order_line_ids):
                    if vals['billing_route'] != job.billing_route:
                        raise UserError(_('Billing has started. Keep the existing route to prevent duplicate stock moves or charges.'))
        if 'state' in vals:
            for job in self:
                job._validate_transition(vals['state'])
        return super().write(vals)

    def _validate_transition(self, state):
        self.ensure_one()
        if state == self.state:
            return
        allowed = {'new': ['inspection', 'cancel'], 'inspection': ['approval', 'cancel'],
                   'approval': ['parts', 'repair', 'cancel'], 'parts': ['repair', 'cancel'],
                   'repair': ['quality', 'parts', 'cancel'], 'quality': ['repair', 'ready'],
                   'ready': ['repair', 'done'], 'done': [], 'cancel': []}
        if state not in allowed[self.state]:
            raise UserError(_('Follow the job workflow using the action buttons.'))
        if state == 'approval':
            if not self.inspection_ids or any(l.result == 'unchecked' for l in self.inspection_ids):
                raise UserError(_('Complete the inspection before requesting approval.'))
            if not self.sale_order_id.order_line.filtered(lambda l: not l.display_type):
                raise UserError(_('Create an estimate with parts or services first.'))
        if state in ('parts', 'repair', 'quality', 'ready', 'done'):
            self._check_approval()
        if state == 'ready':
            if not self.quality_passed or any(t.state != 'done' for t in self.task_ids):
                raise UserError(_('Complete every work task and pass the final quality check.'))
        if state == 'done' and (not self.released_to or not self.release_reference):
            raise UserError(_('Record who collected the vehicle and the handover reference.'))
        if state == 'cancel' and self.sale_order_id and (self.sale_order_id.state == 'sale' or self.sale_order_id.invoice_ids or self.sale_order_id.sudo().pos_order_line_ids):
            raise UserError(_('Resolve the linked sales, stock and billing documents before cancellation.'))

    def _check_approval(self):
        self.ensure_one()
        order = self.sale_order_id.sudo()
        if not self.approved_at or not order or order.state == 'cancel' or self.currency_id.compare_amounts(self.approved_amount, order.amount_total):
            raise UserError(_('Record customer approval for the current estimate before proceeding.'))
        if order.write_date and order.write_date > self.approved_at:
            # Price/line edits explicitly invalidate approval in sale.order.line; ordinary invoice writes do not.
            if not self.approval_reference:
                raise UserError(_('The estimate changed. Obtain customer approval again.'))

    def action_inspect(self):
        for job in self:
            if not job.inspection_ids:
                job.action_load_inspection()
            job.state = 'inspection'

    def action_load_inspection(self):
        for job in self:
            if job.inspection_ids:
                raise UserError(_('A checklist already exists. Edit its lines without replacing recorded findings.'))
            template = job.inspection_template_id or self.env.ref('odeys_workshop.inspection_general')
            job.inspection_ids = [Command.create({'name': line.name, 'sequence': line.sequence, 'section': line.section}) for line in template.line_ids]

    def action_request_approval(self):
        self.write({'state': 'approval'})

    def action_record_approval(self):
        if not self.env.su and not self.env.user.has_group('odeys_workshop.group_workshop_manager'):
            raise UserError(_('Only a workshop manager can record customer approval.'))
        for job in self:
            if job.state not in ('approval', 'parts', 'repair', 'quality', 'ready') or not job.sale_order_id:
                raise UserError(_('Complete the inspection and prepare the estimate before recording approval.'))
            if not job.approval_reference:
                raise UserError(_('Enter the customer approval reference first.'))
            job.write({'approved_amount': job.sale_order_id.amount_total, 'approved_at': fields.Datetime.now(),
                       'approved_by': self.env.user.name})
            job.message_post(body=_('Customer approval recorded for the current estimate.'))

    def action_wait_parts(self):
        self.write({'state': 'parts'})

    def action_start(self):
        self.write({'state': 'repair'})

    def action_quality(self):
        self.write({'state': 'quality'})

    def action_ready(self):
        self.write({'state': 'ready'})

    def action_collect(self):
        for job in self:
            job.write({'state': 'done', 'collection_date': fields.Datetime.now()})
            job.vehicle_id.write({'next_service_date': job.next_service_date,
                                  'next_service_odometer': job.next_service_odometer})

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def action_estimate(self):
        self.ensure_one()
        if not self.sale_order_id:
            self.env.cr.execute('SELECT id FROM odeys_job WHERE id = %s FOR UPDATE', [self.id])
            self.invalidate_recordset(['sale_order_id'])
            if not self.sale_order_id:
                self.sale_order_id = self.env['sale.order'].create({
                    'partner_id': self.partner_id.id, 'company_id': self.company_id.id,
                    'odeys_job_id': self.id, 'origin': self.name,
                    'client_order_ref': '%s · %s' % (self.name, self.registration),
                    'note': _('Vehicle: %(vehicle)s | Odometer: %(reading)s %(unit)s | Job: %(job)s',
                              vehicle=self.registration, reading=self.odometer_in, unit=self.odometer_unit, job=self.name),
                })
        return self._open('sale.order', self.sale_order_id)

    def action_invoice(self):
        self.ensure_one()
        self._check_approval()
        if self.billing_route != 'invoice':
            raise UserError(_('This job uses POS settlement. Open POS and retrieve its quotation.'))
        if self.sale_order_id.state in ('draft', 'sent'):
            self.sale_order_id.action_confirm()
        return self._open('sale.order', self.sale_order_id)

    def action_pos(self):
        self.ensure_one()
        self._check_approval()
        if self.billing_route != 'pos':
            raise UserError(_('This job uses back-office invoicing.'))
        return self.env['ir.actions.actions']._for_xml_id('point_of_sale.action_pos_config_kanban')

    def action_invoices(self):
        self.ensure_one()
        return self._open('account.move', self.invoice_ids | self.sale_order_id.invoice_ids)

    def action_pickings(self):
        self.ensure_one()
        return self._open('stock.picking', self.sale_order_id.picking_ids)

    def action_pos_orders(self):
        self.ensure_one()
        return self.sale_order_id.action_view_pos_order()

    def action_purchases(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Job Purchases'), 'res_model': 'purchase.order',
                'view_mode': 'list,form', 'domain': [('odeys_job_id', '=', self.id)],
                'context': {'default_odeys_job_id': self.id, 'default_origin': self.name, 'default_company_id': self.company_id.id}}

    def _open(self, model, records):
        return {'type': 'ir.actions.act_window', 'name': _('Workshop Documents'), 'res_model': model,
                'view_mode': 'form' if len(records) == 1 else 'list,form',
                'res_id': records.id if len(records) == 1 else False, 'domain': [('id', 'in', records.ids)]}


class InspectionTemplate(models.Model):
    _name = 'odeys.inspection.template'
    _description = 'Inspection Template'
    name = fields.Char(required=True)
    line_ids = fields.One2many('odeys.inspection.item', 'template_id')


class InspectionItem(models.Model):
    _name = 'odeys.inspection.item'
    _description = 'Inspection Template Item'
    _order = 'sequence, id'
    template_id = fields.Many2one('odeys.inspection.template', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    section = fields.Char(required=True)
    name = fields.Char(required=True)


class InspectionLine(models.Model):
    _name = 'odeys.inspection.line'
    _description = 'Vehicle Inspection Finding'
    _order = 'sequence, id'
    job_id = fields.Many2one('odeys.job', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='job_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    section = fields.Char()
    name = fields.Char(required=True)
    result = fields.Selection([('unchecked', 'Not Checked'), ('pass', 'Pass'), ('advisory', 'Attention'), ('fail', 'Urgent'), ('na', 'N/A')], default='unchecked', required=True)
    measurement = fields.Char('Reading / Measurement')
    notes = fields.Text()
    photo = fields.Image(max_width=1600, max_height=1600)


class Task(models.Model):
    _name = 'odeys.task'
    _description = 'Workshop Work Task'
    _order = 'sequence, id'
    job_id = fields.Many2one('odeys.job', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='job_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    technician_id = fields.Many2one('res.users')
    state = fields.Selection([('todo', 'To Do'), ('doing', 'In Progress'), ('done', 'Done')], default='todo', required=True)
    notes = fields.Text()


class ProgressUpdate(models.Model):
    _name = 'odeys.update'
    _description = 'Customer Progress Update'
    _order = 'date desc, id desc'
    job_id = fields.Many2one('odeys.job', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='job_id.company_id', store=True)
    name = fields.Char('Title', required=True)
    body = fields.Text('Customer Message', required=True)
    date = fields.Datetime(default=fields.Datetime.now, required=True)
    published = fields.Boolean('Visible to Customer', default=False)
    photo = fields.Image(max_width=1600, max_height=1600)
    author_id = fields.Many2one('res.users', default=lambda s: s.env.user, readonly=True)


class TimeEntry(models.Model):
    _name = 'odeys.time'
    _description = 'Workshop Labour Time'
    job_id = fields.Many2one('odeys.job', required=True, ondelete='cascade')
    company_id = fields.Many2one(related='job_id.company_id', store=True)
    technician_id = fields.Many2one('res.users', required=True)
    date = fields.Date(default=fields.Date.context_today, required=True)
    name = fields.Char('Work Performed', required=True)
    hours = fields.Float(required=True)
    billable = fields.Boolean(default=True, help='Reference for estimating. Add chargeable labour to the sales quotation; time entries do not bill automatically.')

    @api.constrains('hours')
    def _check_hours(self):
        if any(t.hours <= 0 or t.hours > 24 for t in self):
            raise ValidationError(_('A time entry must be greater than zero and no more than 24 hours.'))
