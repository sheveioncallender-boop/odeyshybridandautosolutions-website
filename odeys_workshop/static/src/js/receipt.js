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
