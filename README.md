# Odey's Hybrid & Auto Solutions — Odoo 19 Community

Custom module by Spxcorp Limited. The repository root contains the installable `odeys_workshop` addon.

Includes vehicle files, workshop job cards and inspections, booking requests, a branded website, private customer progress updates, sales/POS/invoice links, printed job cards, branded receipt extensions, and 24 demonstration services. Uses Odoo Community Sales, Inventory, Purchase, Invoicing and POS; no Enterprise dependency.

## Deployment

Connect this repository's `main` branch in the Odey's CloudPepper instance Addons. Update the repository, restart that instance, update the Odoo Apps List and install **Odey's — Workshop, Website & POS**. All required Community apps install as dependencies. Configure the company currency to TTD before loading or transacting with demonstration data.

The first installation sets the default website homepage to `/odeys`, installs the official client-supplied logo, adds website menus and seeds three fictional vehicle jobs plus a sample booking. Upgrades retain edited prices and records. The identity is applied to the default demo company or the named Odey's company. The 1.1.x migrations update the official logo, including a PDF-compatible image copy, and TTD display without reseeding edited records.

## Demo data

24 service products in Hybrid, Mechanical, Bodywork and Detailing categories are available in POS. Amounts are illustrative; all products carry a **Demonstration Price** flag and explanatory sales description. No tax has been assumed for these sample products. Verify real prices, tax status and inclusions before customer use.

Three fictional jobs show inspection, work in progress and ready for collection. Their registrations are `DEMO001`, `DEMO002` and `DEMO003`. Fresh installations seed quotations without transactions. The configured demo instance also contains a labelled POS test sale with a paid invoice and a separate back-office draft invoice; see `docs/VALIDATION.md`. No messages are sent to real customers.

## Operating flow

1. Review website booking requests, confirm an appointment, select/create a customer and vehicle, then Check In.
2. Record registration/VIN, odometer, fuel, keys, belongings and existing damage. Complete the inspection checklist with readings, findings and photos.
3. Add parts and services to the job's single linked sales quotation. Record customer approval and its reference; financial or scope edits invalidate approval.
4. Assign work tasks, record labour time and publish selected progress notes/photos. Customers sign in at `/my/garage`; only their company's linked vehicles/jobs are visible. The page checks for updates every 20 seconds while open. This is a progress portal, not a video feed or a WhatsApp/SMS notification service.
5. Choose one billing route. Invoice jobs use normal Sales confirmation and invoicing. POS jobs are retrieved through the native POS Quotations/Orders screen and settled there; create the invoice from the POS transaction if requested. Do not separately ring up the same service again.
6. Complete work tasks and the quality check. Record collection, handover reference and next-service details.

Labour entries measure work time; they do not add invoice charges automatically. Add billable labour to the quotation. Insurance excess is a reference field, not automatic split billing. Purchases link to the job; native Odoo stock receipts and delivery validation remain required.

## Branding and receipts

Blue/black/silver website, backend and POS assets. Receipt headers include vehicle/job/odometer data for linked workshop quotations and preserve Odoo's normal payment/tax lines. Company/POS logo, header/footer and TTD currency must be verified on the target instance. Thermal printer width and physical output must be checked with the actual printer.

## Access and data

Workshop users manage operational records; Workshop Managers receive the standard Sales/POS/Purchase/Inventory manager roles. Portal users have no direct ORM access to workshop models. Customer endpoints expose only a selected set of progress fields and published photos, scoped to the signed-in commercial customer and website company. Staff use the standard Contacts portal invitation flow; this module does not create passwords or send invitations.

Public bookings use CSRF protection, input limits, a honeypot and per-email request throttling. Requests are not guaranteed appointments; staff confirm times and capacity. Website staff should review spam and configure infrastructure rate limiting for production traffic.

## Verification

GitHub Actions runs installation and transaction tests on the official Odoo 19 image and PostgreSQL 16. See `docs/VALIDATION.md` for observed results; code existence or syntax checks alone do not imply that deployment or live testing has passed.

Before uninstalling, export vehicle/job/inspection records and back up the database. Odoo removes custom model data on uninstall. The previous default website homepage is restored when still owned by this module; normal accounting documents should be retained through Odoo's standard retention process.
