from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    odeys_job_id = fields.Many2one('odeys.job', 'Workshop Job', copy=False, index=True, check_company=True)
    odeys_vehicle = fields.Char(related='odeys_job_id.registration', string='Vehicle', store=True)
    _job_unique = models.Constraint('unique(odeys_job_id)', 'A workshop job can have only one billing order.')

    def action_confirm(self):
        for order in self:
            if order.odeys_job_id:
                order.odeys_job_id._check_approval()
        return super().action_confirm()

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        if self.odeys_job_id:
            vals['odeys_job_id'] = self.odeys_job_id.id
        return vals

    def _create_invoices(self, grouped=False, final=False, date=None):
        for order in self:
            if order.odeys_job_id and order.odeys_job_id.billing_route == 'pos':
                raise UserError(_('Invoice this job from its POS settlement. Back-office invoicing is disabled for POS jobs.'))
        return super()._create_invoices(grouped=grouped, final=final, date=date)

    def write(self, vals):
        if {'partner_id', 'company_id', 'pricelist_id', 'fiscal_position_id'} & vals.keys():
            for order in self.filtered('odeys_job_id'):
                if any(vals.get(k, order[k].id) != order[k].id for k in ('partner_id', 'company_id')):
                    raise UserError(_('Change the customer or company by creating a new workshop job.'))
                order.odeys_job_id.write({'approved_at': False, 'approval_reference': False})
        return super().write(vals)


class SaleLine(models.Model):
    _inherit = 'sale.order.line'

    def _invalidate_workshop_approval(self):
        jobs = self.order_id.odeys_job_id
        if jobs:
            jobs.write({'approved_at': False, 'approval_reference': False})

    @api.model_create_multi
    def create(self, vals_list):
        result = super().create(vals_list)
        result.filtered(lambda l: not l.is_downpayment)._invalidate_workshop_approval()
        return result

    def write(self, vals):
        financial = {'product_id', 'product_uom_qty', 'price_unit', 'discount', 'tax_ids', 'name', 'product_uom_id'}
        if financial & vals.keys():
            self.filtered(lambda l: not l.is_downpayment)._invalidate_workshop_approval()
        return super().write(vals)

    def unlink(self):
        self.filtered(lambda l: not l.is_downpayment)._invalidate_workshop_approval()
        return super().unlink()


class PosOrder(models.Model):
    _inherit = 'pos.order'
    odeys_job_ids = fields.Many2many('odeys.job', compute='_compute_jobs', string='Workshop Jobs')

    @api.depends('lines.sale_order_origin_id.odeys_job_id')
    def _compute_jobs(self):
        for order in self:
            order.odeys_job_ids = order.lines.sale_order_origin_id.odeys_job_id

    def _prepare_invoice_vals(self):
        vals = super()._prepare_invoice_vals()
        jobs = self.lines.sale_order_origin_id.odeys_job_id
        if len(jobs) == 1:
            vals['odeys_job_id'] = jobs.id
        return vals

    def action_pos_order_paid(self):
        for order in self:
            if not order.is_refund:
                for job in order.lines.sale_order_origin_id.odeys_job_id:
                    job._check_approval()
                    if job.billing_route != 'pos':
                        raise UserError(_('This workshop job uses back-office invoicing. Do not settle it again in POS.'))
        return super().action_pos_order_paid()


class Invoice(models.Model):
    _inherit = 'account.move'
    odeys_job_id = fields.Many2one('odeys.job', 'Workshop Job', copy=False, check_company=True)


class Purchase(models.Model):
    _inherit = 'purchase.order'
    odeys_job_id = fields.Many2one('odeys.job', 'Workshop Job', check_company=True, index=True)


class Product(models.Model):
    _inherit = 'product.template'
    odeys_service = fields.Boolean('Workshop Service')
    odeys_demo_price = fields.Boolean('Demonstration Price', default=False)
    odeys_price_reviewed = fields.Boolean('Workshop Price Approved', default=False,
        help='Enable after reviewing the service price and taxes. Seeded services cannot be sold until approved.')


class PosLine(models.Model):
    _inherit = 'pos.order.line'

    @api.constrains('product_id', 'price_unit', 'qty')
    def _check_service_price(self):
        for line in self:
            if line.product_id.odeys_service and not line.product_id.odeys_price_reviewed:
                raise UserError(_('Review and approve the service price on the product before selling it.'))


class Website(models.Model):
    _inherit = 'website'
    odeys_brand = fields.Boolean("Odey's Branding")


class ReceiptSale(models.Model):
    _inherit = 'sale.order'
    odeys_job_reference = fields.Char(related='odeys_job_id.name')
    odeys_odometer_reference = fields.Char(compute='_compute_odometer_reference')

    @api.depends('odeys_job_id.odometer_in', 'odeys_job_id.odometer_unit')
    def _compute_odometer_reference(self):
        for sale in self:
            job = sale.odeys_job_id
            sale.odeys_odometer_reference = '%g %s' % (job.odometer_in, job.odometer_unit) if job else False

    @api.model
    def _load_pos_data_fields(self, config):
        return super()._load_pos_data_fields(config) + ['odeys_job_reference', 'odeys_vehicle', 'odeys_odometer_reference']


class ReceiptLine(models.Model):
    _inherit = 'pos.order.line'
    odeys_job_reference = fields.Char(readonly=True)
    odeys_vehicle_reference = fields.Char(readonly=True)
    odeys_odometer_reference = fields.Char(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('sale_order_origin_id'):
                sale = self.env['sale.order'].browse(vals['sale_order_origin_id'])
                vals.update(odeys_job_reference=sale.odeys_job_reference,
                            odeys_vehicle_reference=sale.odeys_vehicle,
                            odeys_odometer_reference=sale.odeys_odometer_reference)
        return super().create(vals_list)

    @api.model
    def _load_pos_data_fields(self, config):
        return super()._load_pos_data_fields(config) + ['odeys_job_reference', 'odeys_vehicle_reference', 'odeys_odometer_reference']
