from functools import wraps

from flask import current_app, redirect, request, session, url_for


def login_required(view):
	@wraps(view)
	def wrapped(*args, **kwargs):
		if session.get("admin_authenticated"):
			return view(*args, **kwargs)
		return redirect(url_for("admin.login", next=request.path))

	return wrapped


def check_password(password):
	return password == current_app.config["ADMIN_PASSWORD"]


def check_username(username):
	expected = current_app.config.get("ADMIN_USERNAME", "admin")
	return username == expected
