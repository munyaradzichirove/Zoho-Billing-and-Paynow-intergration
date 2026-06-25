import json
from datetime import datetime, timezone

from .db import get_db, row_to_dict


CLIENT_FIELDS = [
	"display_name",
	"enabled",
	"zoho_organization_id",
	"zoho_api_domain",
	"zoho_accounts_domain",
	"zoho_client_id",
	"zoho_client_secret",
	"zoho_refresh_token",
	"zoho_access_token",
	"zoho_token_expires_at",
	"paynow_integration_id",
	"paynow_integration_key",
	"paynow_email",
	"paynow_result_url",
	"paynow_return_url",
	"payment_mode",
	"payment_description",
]


def utc_now():
	return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_clients():
	return get_db().execute("SELECT * FROM clients ORDER BY display_name").fetchall()


def get_client(client_id):
	return row_to_dict(get_db().execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone())


def save_client(form, client_id=None):
	values = {field: (form.get(field) or "").strip() for field in CLIENT_FIELDS}
	values["enabled"] = 1 if form.get("enabled") else 0

	if not values["zoho_api_domain"]:
		values["zoho_api_domain"] = "https://www.zohoapis.com"
	if not values["zoho_accounts_domain"]:
		values["zoho_accounts_domain"] = "https://accounts.zoho.com"
	if not values["payment_mode"]:
		values["payment_mode"] = "cash"
	if not values["payment_description"]:
		values["payment_description"] = "Applied payment from Paynow middleware"

	db = get_db()
	if client_id:
		assignments = ", ".join(f"{field} = ?" for field in CLIENT_FIELDS)
		params = [values[field] for field in CLIENT_FIELDS]
		params.extend([utc_now(), client_id])
		db.execute(f"UPDATE clients SET {assignments}, updated_at = ? WHERE id = ?", params)
	else:
		fields = ", ".join(CLIENT_FIELDS)
		placeholders = ", ".join("?" for _ in CLIENT_FIELDS)
		params = [values[field] for field in CLIENT_FIELDS]
		db.execute(f"INSERT INTO clients ({fields}) VALUES ({placeholders})", params)
	db.commit()


def list_transactions(client_id=None, limit=100):
	db = get_db()
	if client_id:
		return db.execute(
			"""
			SELECT transactions.*, clients.display_name
			FROM transactions
			JOIN clients ON clients.id = transactions.client_id
			WHERE client_id = ?
			ORDER BY transactions.created_at DESC
			LIMIT ?
			""",
			(client_id, limit),
		).fetchall()

	return db.execute(
		"""
		SELECT transactions.*, clients.display_name
		FROM transactions
		JOIN clients ON clients.id = transactions.client_id
		ORDER BY transactions.created_at DESC
		LIMIT ?
		""",
		(limit,),
	).fetchall()


def get_transaction(transaction_id):
	return row_to_dict(
		get_db().execute("SELECT * FROM transactions WHERE transaction_id = ?", (transaction_id,)).fetchone()
	)


def create_transaction(client_id, transaction_id, payload, poll_url=None, guid=None):
	db = get_db()
	db.execute(
		"""
		INSERT INTO transactions (
			client_id, transaction_id, poll_url, guid, zoho_invoice_number,
			zoho_invoice_id, customer_name, phone_number, currency, amount,
			status, zoho_sync_status, raw_trigger_payload
		)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Initiated', 'Pending', ?)
		""",
		(
			client_id,
			transaction_id,
			poll_url,
			guid,
			payload.get("invoice_number"),
			payload.get("invoice_id"),
			payload.get("customer_name"),
			payload.get("paynow_number"),
			payload.get("currency"),
			float(payload.get("amount") or 0),
			json.dumps(payload),
		),
	)
	db.commit()


def update_transaction(transaction_id, **values):
	if not values:
		return

	db = get_db()
	values["updated_at"] = utc_now()
	assignments = ", ".join(f"{field} = ?" for field in values)
	params = list(values.values())
	params.append(transaction_id)
	db.execute(f"UPDATE transactions SET {assignments} WHERE transaction_id = ?", params)
	db.commit()
