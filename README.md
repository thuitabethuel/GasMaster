# GasMaster SaaS – LPG Cylinder Management

Flask application for LPG retail operations with business-isolated records, POS sales, cylinder inventory, purchases, customer/supplier directories, finance records, deposits, staff accounts, Super Admin business management and subscription administration.

## Local setup

1. Install Python 3.11+.
2. Create a virtual environment and activate it.
3. Run `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and set `SECRET_KEY` and `DATABASE_URL` (SQLite may be used locally with `sqlite:///gasmaster_saas.db`).
5. Initialize the database with `flask --app app init-db`.
6. Create the platform administrator with `flask --app app create-superadmin`.
7. Start locally with `flask --app app run` or `python app.py`.

## Render deployment

The included `render.yaml` provisions a web service and managed PostgreSQL database. Push this folder to a Git repository and create a Render Blueprint from it. Set the generated `SECRET_KEY`; Render supplies `DATABASE_URL` from the managed database. The app normalizes Render's PostgreSQL URL to the psycopg 3 driver and runs with Gunicorn.

## Current modules

- Tenant/business registration and isolated business records
- Daily sales and gross profit dashboard
- LPG POS supporting multiple cylinder sizes, new-cylinder sales and empty-cylinder exchanges
- Full, empty, damaged and defective cylinder quantities (damaged/defective fields are available in inventory records)
- Stock movement history and purchase receipts
- Customer and supplier directories
- Payments, expenses and deposits
- Staff account creation and password resets
- Super Admin business status and subscription plan administration
- Sales report exports to PDF, Excel and CSV

## Important implementation notes

This is an application starter that has been extended from the supplied SQLite project. Before production use, complete a formal database migration strategy (Alembic), add branch-level assignment and filtering to every operational record, configure CSRF protection, add audit logging and automated backups, and run acceptance/security tests. Subscription records are administrative records only; automated recurring billing/payment gateway integration is not included. Existing business registrations are tenant-isolated, but branch records are currently directory records rather than fully enforced branch-level data partitions.

Create the first Super Admin via the CLI; public registration creates an owner account for a new business.
