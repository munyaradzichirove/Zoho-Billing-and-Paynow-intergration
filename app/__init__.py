import os

from flask import Flask

from .db import close_db, init_db


def load_env_file(path=".env"):
	if not os.path.exists(path):
		return
	with open(path) as env_file:
		for line in env_file:
			line = line.strip()
			if not line or line.startswith("#") or "=" not in line:
				continue
			key, value = line.split("=", 1)
			os.environ.setdefault(key.strip(), value.strip())


def create_app():
	load_env_file()

	app = Flask(
		__name__,
		instance_relative_config=True,
		template_folder="templates",
		static_folder="static",
	)
	app.config.from_mapping(
		SECRET_KEY=os.getenv("FLASK_SECRET_KEY", "dev-only-secret"),
		DATABASE_PATH=os.getenv("DATABASE_PATH", os.path.join(app.instance_path, "zoho_paynow.sqlite3")),
		ADMIN_USERNAME=os.getenv("ADMIN_USERNAME", "admin"),
		ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD", "change-me"),
		PUBLIC_BASE_URL=os.getenv("PUBLIC_BASE_URL", "http://localhost:5050").rstrip("/"),
	)

	os.makedirs(app.instance_path, exist_ok=True)
	init_db(app)
	app.teardown_appcontext(close_db)

	from .admin import bp as admin_bp
	from .api import bp as api_bp

	app.register_blueprint(admin_bp)
	app.register_blueprint(api_bp)

	@app.get("/")
	def index():
		from flask import redirect, url_for

		return redirect(url_for("admin.clients"))

	return app
