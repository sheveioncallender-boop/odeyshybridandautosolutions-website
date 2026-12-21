# Demo validation — 20 December 2026

Target: Odoo 19 Community at odeyshybridandautosolutions.spxcorp.site.
Module: Odey's — Workshop, Website & POS, version 19.0.1.1.2.

## Completed live

- Applied the supplied official Odey's logo to the website, company identity, invoice reports and POS receipt; kept the original artwork. Added a format-compatible app icon.
- Configured the company address, phone, email, blue document colours and TTD currency (TTD$ before amounts).
- Loaded 24 illustrative services across Hybrid, Mechanical, Body and Detailing, plus fictional customers, vehicles, jobs and a booking.
- Submitted a separate website booking using DEMO005 and an example.invalid email; verified its arrival in back-office Bookings.
- Settled S00003 through the native POS quotation/order flow, with an invoice, for fictional Taylor — DEMO Customer: TTD$1,200, recorded as demo cash. Invoice INV/2026/00001 is paid; the corresponding workshop job shows one POS order and one invoice.
- Confirmed the receipt contains the official logo, company contact details, DEMO003, JOB/2026/00003, 52,200 km, customer, service lines, total and payment.
- Confirmed the POS service cards show full service names and prices in TTD.
- Confirmed S00002 through the back-office invoice route and created a TTD$450 draft invoice for Jordan — DEMO Customer, with DEMO002, job and odometer information. It remains a draft.

## Automated verification

Python syntax, XML parsing, manifest file references and asset existence checks pass locally. Integration signatures and QWeb targets were checked against official Odoo 19 source.

The final 17-case suite passed with zero failures and zero errors on commit 4f7352a (GitHub Actions run 50702497379).

Downloaded and visually checked the final live PDFs: the paid invoice fits one A4 page; the job card spans two A4 pages with repeated inspection headings, readable handover fields and the official logo on both pages. The year prints as 2020. The PDF-compatible logo is present in the native invoice download as well as the job-card report. The final portal header/footer contain the correct business identity and contact details.

GitHub Actions installs the complete module in a fresh Odoo 19/PostgreSQL database and runs transaction and HTTP integration cases. Coverage includes registration normalization, inspection/approval/quality/handover gates, billing-route restrictions, estimate idempotency, company and customer ownership, unpublished update privacy, public pages, portal branding, app-icon loading and job-card rendering.

The local workspace cannot bind database sockets; runtime installation results come from GitHub Actions and the designated demo instance.

## Demo boundaries

All seeded prices and service inclusions are illustrative. Taxes are cleared on sample services; this is not a determination of the client's tax registration or final tax setup. Customer records, approval notes, bookings and the recorded sale are fictional. No customer emails or SMS were sent.

The register has a zero opening balance and a fictional TTD$1,200 cash sale from verification. This is demo data, not actual cash received.

Customer progress refreshes every 20 seconds and shows only staff-published updates. Customers must be linked to the correct customer record and given standard Odoo portal access. Booking requests require workshop confirmation. SMS, WhatsApp and live video are not included.

Thermal-printer output, cash drawer hardware and customer device testing require the client's actual equipment. Do not use the demo pricing and transactions as production accounting data.
