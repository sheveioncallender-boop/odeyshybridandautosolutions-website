from odoo import api, SUPERUSER_ID
from odoo.addons.odeys_workshop.hooks import _refresh_brand

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _refresh_brand(env)
    # Only replace cached PDFs for fictional demonstration invoices.
    for invoice in env['account.move'].search([('odeys_job_id.is_demo', '=', True)]):
        if invoice.invoice_pdf_report_id:
            pdf, _ = env['ir.actions.report']._render_qweb_pdf('account.account_invoices', res_ids=invoice.ids)
            invoice.invoice_pdf_report_id.write({'raw': pdf})
