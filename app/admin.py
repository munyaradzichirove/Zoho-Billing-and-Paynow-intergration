from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, session, url_for

from .db import get_db
from .models import get_client, get_clients, get_transaction, list_transactions, save_client
from .security import check_password, check_username, login_required
from .zoho import refresh_token, record_payment

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/login", methods=("GET", "POST"))
def login():
	if request.method == "POST":
		if check_username(request.form.get("username")) and check_password(request.form.get("password")):
			session["admin_authenticated"] = True
			return redirect(request.args.get("next") or url_for("admin.clients"))
		flash("Invalid username or password", "error")

	return render_template("login.html")


@bp.post("/logout")
def logout():
	session.clear()
	return redirect(url_for("admin.login"))


@bp.get("/clients")
@login_required
def clients():
	return render_template("clients.html", clients=get_clients(), transactions=list_transactions(limit=12))


@bp.route("/clients/new", methods=("GET", "POST"))
@login_required
def new_client():
	if request.method == "POST":
		save_client(request.form)
		flash("Client saved", "success")
		return redirect(url_for("admin.clients"))

	return render_template("client_form.html", client=None, public_base_url=current_app.config["PUBLIC_BASE_URL"])


@bp.route("/clients/<int:client_id>/edit", methods=("GET", "POST"))
@login_required
def edit_client(client_id):
	client = get_client(client_id)
	if not client:
		flash("Client not found", "error")
		return redirect(url_for("admin.clients"))

	if request.method == "POST":
		save_client(request.form, client_id=client_id)
		flash("Client updated", "success")
		return redirect(url_for("admin.edit_client", client_id=client_id))

	transactions = list_transactions(client_id=client_id, limit=50)
	return render_template(
		"client_form.html",
		client=client,
		transactions=transactions,
		public_base_url=current_app.config["PUBLIC_BASE_URL"],
	)


@bp.post("/clients/<int:client_id>/refresh-token")
@login_required
def refresh_client_token(client_id):
	client = get_client(client_id)
	if not client:
		return jsonify({"status": "error", "message": "Client not found"}), 404

	try:
		payload = refresh_token(client, get_db())
	except Exception as exc:
		return jsonify({"status": "error", "message": str(exc)}), 500

	return jsonify(
		{
			"status": "success",
			"message": "Zoho access token refreshed",
			"expires_in": payload.get("expires_in"),
		}
	)


@bp.post("/transactions/<transaction_id>/mark-pending")
@login_required
def mark_pending(transaction_id):
	get_db().execute(
		"UPDATE transactions SET zoho_sync_status = 'Pending', zoho_error = NULL WHERE transaction_id = ?",
		(transaction_id,),
	)
	get_db().commit()
	flash("Transaction marked pending", "success")
	return redirect(request.referrer or url_for("admin.clients"))


@bp.post("/transactions/<transaction_id>/sync")
@login_required
def sync_transaction(transaction_id):
	transaction = get_transaction(transaction_id)
	if not transaction:
		flash("Transaction not found", "error")
		return redirect(request.referrer or url_for("admin.clients"))
	if transaction.get("zoho_sync_status") == "Completed":
		flash("Transaction is already synced with Zoho", "success")
		return redirect(request.referrer or url_for("admin.clients"))

	client = get_client(transaction["client_id"])
	try:
		record_payment(client, get_db(), transaction)
		flash("Transaction synced with Zoho", "success")
	except Exception as exc:
		get_db().execute(
			"UPDATE transactions SET zoho_sync_status = 'Failed', zoho_error = ? WHERE transaction_id = ?",
			(str(exc), transaction_id),
		)
		get_db().commit()
		flash(str(exc), "error")

	return redirect(request.referrer or url_for("admin.clients"))
