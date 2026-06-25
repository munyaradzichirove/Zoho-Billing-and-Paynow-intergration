from datetime import datetime, timedelta, timezone

import requests

from .models import update_transaction


def utc_now():
	return datetime.now(timezone.utc).replace(microsecond=0)


def base_url(client, field, default):
	return (client.get(field) or default).rstrip("/")


def token_expired(client):
	expires_at = client.get("zoho_token_expires_at")
	if not expires_at:
		return True

	try:
		expires = datetime.fromisoformat(expires_at)
	except ValueError:
		return True

	return expires <= utc_now() + timedelta(minutes=5)


def refresh_token(client, db):
	response = requests.post(
		f"{base_url(client, 'zoho_accounts_domain', 'https://accounts.zoho.com')}/oauth/v2/token",
		data={
			"refresh_token": client["zoho_refresh_token"],
			"client_id": client["zoho_client_id"],
			"client_secret": client["zoho_client_secret"],
			"grant_type": "refresh_token",
		},
		timeout=30,
	)
	payload = response.json()
	if response.status_code >= 400 or not payload.get("access_token"):
		raise RuntimeError(f"Could not refresh Zoho token: {payload}")

	expires_in = int(payload.get("expires_in") or 3600)
	expires_at = (utc_now() + timedelta(seconds=expires_in - 60)).isoformat()
	db.execute(
		"""
		UPDATE clients
		SET zoho_access_token = ?, zoho_token_expires_at = ?, zoho_last_refresh_at = ?, updated_at = ?
		WHERE id = ?
		""",
		(payload["access_token"], expires_at, utc_now().isoformat(), utc_now().isoformat(), client["id"]),
	)
	db.commit()
	client["zoho_access_token"] = payload["access_token"]
	client["zoho_token_expires_at"] = expires_at
	return payload


def headers(client, db, force_refresh=False):
	if force_refresh or token_expired(client) or not client.get("zoho_access_token"):
		refresh_token(client, db)

	return {
		"Authorization": f"Zoho-oauthtoken {client['zoho_access_token']}",
		"X-com-zoho-subscriptions-organizationid": client["zoho_organization_id"],
		"Content-Type": "application/json",
	}


def zoho_request(client, db, method, path, refresh_on_failure=False, **kwargs):
	url = f"{base_url(client, 'zoho_api_domain', 'https://www.zohoapis.com')}{path}"
	response = requests.request(method, url, headers=headers(client, db), timeout=30, **kwargs)
	if response.status_code in (401, 403) or (refresh_on_failure and response.status_code >= 400):
		response = requests.request(method, url, headers=headers(client, db, force_refresh=True), timeout=30, **kwargs)

	try:
		payload = response.json()
	except ValueError:
		payload = {"raw_response": response.text}

	if response.status_code >= 400:
		raise RuntimeError(f"Zoho API error: {payload}")

	return payload


def find_invoice(client, db, invoice_number=None, invoice_id=None):
	if invoice_number:
		payload = zoho_request(client, db, "GET", "/billing/v1/invoices", params={"invoice_number": invoice_number})
		invoices = payload.get("invoices") or []
		if not invoices:
			raise RuntimeError(f"Could not find Zoho invoice {invoice_number}")
		return invoices[0]

	if invoice_id:
		payload = zoho_request(client, db, "GET", f"/billing/v1/invoices/{invoice_id}")
		return payload.get("invoice") or payload

	raise RuntimeError("Missing Zoho invoice number or id")


def record_payment(client, db, transaction):
	invoice = find_invoice(
		client,
		db,
		invoice_number=transaction.get("zoho_invoice_number"),
		invoice_id=transaction.get("zoho_invoice_id"),
	)
	invoice_id = invoice.get("invoice_id")
	customer_id = invoice.get("customer_id")
	invoice_number = invoice.get("invoice_number")

	if not invoice_id or not customer_id:
		raise RuntimeError("Zoho invoice lookup did not return invoice_id/customer_id")

	data = {
		"customer_id": customer_id,
		"payment_mode": client.get("payment_mode") or "cash",
		"amount": float(transaction.get("amount") or 0),
		"date": utc_now().date().isoformat(),
		"reference_number": transaction.get("paynow_reference") or transaction["transaction_id"],
		"description": client.get("payment_description") or "Applied payment from Paynow middleware",
		"invoices": [{"invoice_id": invoice_id, "amount_applied": float(transaction.get("amount") or 0)}],
	}
	payload = zoho_request(client, db, "POST", "/billing/v1/payments", refresh_on_failure=True, json=data)
	payment_id = (payload.get("payment") or {}).get("payment_id")

	update_transaction(
		transaction["transaction_id"],
		zoho_invoice_number=invoice_number or transaction.get("zoho_invoice_number"),
		zoho_invoice_id=invoice_id,
		zoho_customer_id=customer_id,
		zoho_payment_id=payment_id,
		zoho_sync_status="Completed",
		zoho_error=None,
		status="Completed",
	)
	return payload
