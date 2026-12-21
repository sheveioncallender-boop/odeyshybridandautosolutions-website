/** @odoo-module **/
import { patch } from '@web/core/utils/patch';
import { ReceiptHeader } from '@point_of_sale/app/screens/receipt_screen/receipt/receipt_header/receipt_header';
patch(ReceiptHeader.prototype, {
    get workshopReferences() {
        const refs = new Map();
        for (const line of this.order.lines || []) {
            const sale = line.sale_order_origin_id;
            const name = line.odeys_job_reference || sale?.odeys_job_reference;
            if (name) refs.set(name, {
                name,
                vehicle: line.odeys_vehicle_reference || sale?.odeys_vehicle || '',
                odometer: line.odeys_odometer_reference || sale?.odeys_odometer_reference || '',
            });
        }
        return [...refs.values()];
    },
});

import { ProductCard } from '@point_of_sale/app/components/product_card/product_card';
import { usePos } from '@point_of_sale/app/hooks/pos_hook';
import { formatCurrency } from '@web/core/currency';
patch(ProductCard.prototype, {
    setup() {
        super.setup?.();
        this.odeysPos = usePos();
    },
    get odeysDisplayPrice() {
        const order = this.odeysPos.getOrder();
        const product = this.props.product;
        const tax = product.getTaxDetails({overridedValues: {
            pricelist: order?.pricelist_id,
            fiscalPosition: order?.fiscal_position_id,
        }});
        const amount = this.odeysPos.config.iface_tax_included === 'total'
            ? tax.total_included : tax.total_excluded;
        return formatCurrency(amount, this.odeysPos.config.currency_id.id);
    },
});
