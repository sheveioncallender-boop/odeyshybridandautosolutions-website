# Validation status

Build date: 20 December 2026. Initial development version: 19.0.1.0.0.

- Passed locally: Python AST/syntax, XML parsing, manifest data/asset existence, JavaScript syntax.
- Compared integration signatures and template targets with official Odoo 19.0 source.
- Runtime installation/tests: pending GitHub Actions and target-instance deployment.
- Live website, customer isolation, POS settlement/receipt, invoice and printed job card checks: pending.
- Physical thermal-printer check: requires the client's printer.

The local workspace prevents creation of database sockets, so an isolated local PostgreSQL/Odoo runtime could not start. Runtime results must come from CI or the designated demo instance.
