# Zoho Paynow Middleware

Standalone Flask middleware for connecting Zoho Billing invoices to Paynow payments.

Each client has its own settings record containing Zoho OAuth/Billing settings and Paynow integration settings. Zoho calls the middleware to initiate a Paynow mobile prompt; Paynow calls back into the middleware; the middleware records the payment in Zoho Billing.

## Quick Start

```bash
cd zoho_paynow
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/init_db.py
flask --app app run --host 0.0.0.0 --port 5050
```

Open:

```text
http://localhost:5050/admin/clients
```

Default admin password comes from `ADMIN_PASSWORD` in `.env`.

## Deploying On Another System

Copy the `zoho_paynow` folder to the new server, then run:

```bash
cd zoho_paynow
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set real values:

```text
FLASK_SECRET_KEY=use-a-long-random-secret
ADMIN_USERNAME=admin
ADMIN_PASSWORD=use-a-strong-password
DATABASE_PATH=instance/zoho_paynow.sqlite3
PUBLIC_BASE_URL=https://your-domain.example.com
```

Create or update the database schema:

```bash
python scripts/init_db.py
```

That command creates the SQLite database if it does not exist and applies the table definitions from `schema.sql`. It is safe to run again after updates because it uses `CREATE TABLE IF NOT EXISTS` and includes small migrations for columns added later.

Start the app manually for testing:

```bash
flask --app app --debug run --host 0.0.0.0 --port 5050
```

For production, run it behind a process manager such as `systemd`, Supervisor, Docker, or Gunicorn. Example Gunicorn install/run:

```bash
pip install gunicorn
gunicorn "app:create_app()" --bind 0.0.0.0:5050
```

After the app is running:

1. Login at `/admin/login`.
2. Create a client record.
3. Fill in Zoho `Instance/Organization ID`, `Client ID`, `Client Secret`, `Refresh Token`, and optionally `Access Token`.
4. Fill in Paynow integration settings.
5. Click `Refresh Token` on the client form to confirm Zoho OAuth is working.
6. Copy the generated Zoho trigger URL into Zoho.
7. Copy the generated Paynow result URL into Paynow.

## Updating An Existing Deployment

After copying new code to the server:

```bash
cd zoho_paynow
. .venv/bin/activate
pip install -r requirements.txt
python scripts/init_db.py
```

Then restart the running service. The schema command should be part of every deployment because new releases may add columns.

## Main Routes

- `GET /admin/clients` - list clients
- `GET|POST /admin/clients/new` - create client settings
- `GET|POST /admin/clients/<client_id>/edit` - edit client settings
- `POST /admin/clients/<client_id>/refresh-token` - refresh a client's Zoho access token
- `POST /api/<client_id>/zoho/paynow` - Zoho custom button/payment trigger
- `POST /api/<client_id>/paynow/webhook` - Paynow result URL
- `POST /api/<client_id>/transactions/<transaction_id>/sync` - retry Zoho sync

## Zoho Trigger Payload

The trigger accepts form data or JSON. Recommended fields:

```json
{
  "invoice_number": "INV-000005",
  "invoice_id": "268489000000119039",
  "customer_name": "Customer Name",
  "amount": "150.00",
  "currency": "USD",
  "paynow_number": "0771234567"
}
```

`invoice_number` is preferred. If only the numeric Zoho `invoice_id` is supplied, the middleware can still fetch the invoice directly and fill in the `INV-...` number.

## Database

The DB is SQLite by default. Set `DATABASE_PATH` in `.env`.

The table creation script is [schema.sql](schema.sql).
# Zoho-Billing-and-Paynow-intergration
