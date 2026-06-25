import json
import uuid

from flask import Blueprint, jsonify, request

from .db import get_db
from .models import create_transaction, get_client, get_transaction, update_transaction
from .paynow_gateway import create_mobile_prompt
from .zoho import record_payment

bp = Blueprint("api", __name__, url_prefix="/api")


def payload():
	if request.is_json:
		data = request.get_json(silent=True) or {}
	else:
		data = request.form.to_dict() or request.args.to_dict()

	for field in ("data", "payload", "invoice"):
		value = data.get(field)
		if isinstance(value, str) and value.strip().startswith("{"):
			try:
				data.update(json.loads(value))
			except ValueError:
				pass

	return data


def normalize_invoice_fields(data):
	invoice = data.get("invoice") if isinstance(data.get("invoice"), dict) else {}
	invoice_number = (
		data.get("invoice_number")
		or data.get("invoice_no")
		or data.get("zoho_invoice_number")
		or invoice.get("invoice_number")
		or invoice.get("invoice_no")
	)
	invoice_id = data.get("invoice_id") or data.get("zoho_invoice_id") or invoice.get("invoice_id") or invoice.get("id")

	if isinstance(data.get("invoice"), str):
		value = data["invoice"]
		if value.upper().startswith("INV-"):
			invoice_number = invoice_number or value
		elif value.isdigit():
			invoice_id = invoice_id or value

	if invoice_number and str(invoice_number).isdigit() and not invoice_id:
		invoice_id = invoice_number
		invoice_number = None

	data["invoice_number"] = invoice_number
	data["invoice_id"] = invoice_id
	return data


def require_client(client_id):
	client = get_client(client_id)
	if not client or not client["enabled"]:
		return None, (jsonify({"status": "error", "message": "Client not found or disabled"}), 404)
	return client, None


@bp.post("/<int:client_id>/zoho/paynow")
def zoho_paynow(client_id):
	client, error = require_client(client_id)
	if error:
		return error

	data = normalize_invoice_fields(payload())
	for field in ("amount", "paynow_number"):
		if not data.get(field):
			return jsonify({"status": "error", "message": f"Missing {field}"}), 400
	if not data.get("invoice_number") and not data.get("invoice_id"):
		return jsonify({"status": "error", "message": "Missing invoice_number or invoice_id"}), 400

	transaction_id = str(uuid.uuid4())
	label = f"Payment for {data.get('invoice_number') or data.get('invoice_id')}"
	if data.get("customer_name"):
		label = f"{label} - {data['customer_name']}"

	try:
		poll_url, guid, raw_paynow = create_mobile_prompt(
			client,
			transaction_id,
			label,
			data["amount"],
			data["paynow_number"],
		)
		create_transaction(client["id"], transaction_id, data, poll_url=poll_url, guid=guid)
	except Exception as exc:
		return jsonify({"status": "error", "message": str(exc)}), 500

	return jsonify(
		{
			"status": "success",
			"message": f"Payment prompt sent to {data['paynow_number']}",
			"transaction_id": transaction_id,
			"poll_url": poll_url,
			"paynow_response": raw_paynow,
		}
	)


@bp.post("/<int:client_id>/paynow/webhook")
def paynow_webhook(client_id):
	client, error = require_client(client_id)
	if error:
		return error

	data = payload()
	transaction_id = data.get("reference")
	if not transaction_id:
		return "missing reference", 400

	transaction = get_transaction(transaction_id)
	if not transaction:
		return "transaction not found", 404

	status = data.get("status") or transaction["status"]
	update_transaction(
		transaction_id,
		status=status,
		paynow_reference=data.get("paynowreference") or transaction.get("paynow_reference"),
		poll_url=data.get("pollurl") or transaction.get("poll_url"),
		raw_webhook_payload=json.dumps(data),
	)

	if str(status).lower() == "paid":
		transaction = get_transaction(transaction_id)
		if transaction.get("zoho_invoice_number") or transaction.get("zoho_invoice_id"):
			try:
				record_payment(client, get_db(), transaction)
			except Exception as exc:
				update_transaction(transaction_id, zoho_sync_status="Failed", zoho_error=str(exc))
				raise
		else:
			update_transaction(
				transaction_id,
				zoho_sync_status="Failed",
				zoho_error="Missing Zoho invoice_number or invoice_id",
			)

	return "ok"


@bp.post("/<int:client_id>/transactions/<transaction_id>/sync")
def sync_transaction(client_id, transaction_id):
	client, error = require_client(client_id)
	if error:
		return error

	transaction = get_transaction(transaction_id)
	if not transaction:
		return jsonify({"status": "error", "message": "Transaction not found"}), 404
	if transaction.get("zoho_sync_status") == "Completed":
		return jsonify({"status": "success", "message": "Transaction is already synced"})

	try:
		payload = record_payment(client, get_db(), transaction)
	except Exception as exc:
		update_transaction(transaction_id, zoho_sync_status="Failed", zoho_error=str(exc))
		return jsonify({"status": "error", "message": str(exc)}), 500

	return jsonify({"status": "success", "zoho_response": payload})
