from pathlib import Path
import os
import sqlite3


def main():
	env_path = Path(".env")
	if env_path.exists():
		for line in env_path.read_text().splitlines():
			line = line.strip()
			if not line or line.startswith("#") or "=" not in line:
				continue
			key, value = line.split("=", 1)
			os.environ.setdefault(key.strip(), value.strip())

	db_path = os.getenv("DATABASE_PATH", "instance/zoho_paynow.sqlite3")
	parent = os.path.dirname(db_path)
	if parent:
		os.makedirs(parent, exist_ok=True)

	schema = Path(__file__).resolve().parents[1] / "schema.sql"
	connection = sqlite3.connect(db_path)
	try:
		connection.executescript(schema.read_text())
		migrate_clients_table(connection)
		add_missing_client_columns(connection)
		connection.commit()
	finally:
		connection.close()

	print(f"Database initialized at {db_path}")


def migrate_clients_table(connection):
	columns = [row[1] for row in connection.execute("PRAGMA table_info(clients)").fetchall()]
	if "client_key" not in columns:
		return

	connection.execute("PRAGMA foreign_keys = OFF")
	connection.executescript(
		"""
		CREATE TABLE IF NOT EXISTS clients_new (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			display_name TEXT NOT NULL,
			enabled INTEGER NOT NULL DEFAULT 1,
			zoho_organization_id TEXT NOT NULL,
			zoho_api_domain TEXT NOT NULL DEFAULT 'https://www.zohoapis.com',
			zoho_accounts_domain TEXT NOT NULL DEFAULT 'https://accounts.zoho.com',
			zoho_client_id TEXT,
			zoho_client_secret TEXT,
			zoho_refresh_token TEXT,
			zoho_access_token TEXT,
			zoho_token_expires_at TEXT,
			zoho_last_refresh_at TEXT,
			paynow_integration_id TEXT NOT NULL,
			paynow_integration_key TEXT NOT NULL,
			paynow_email TEXT NOT NULL,
			paynow_result_url TEXT,
			paynow_return_url TEXT,
			payment_mode TEXT NOT NULL DEFAULT 'cash',
			payment_description TEXT NOT NULL DEFAULT 'Applied payment from Paynow middleware',
			created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
			updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
		);

		INSERT INTO clients_new (
			id, display_name, enabled, zoho_organization_id, zoho_api_domain,
			zoho_accounts_domain, zoho_client_id, zoho_client_secret, zoho_refresh_token,
			zoho_access_token, zoho_token_expires_at, zoho_last_refresh_at,
			paynow_integration_id, paynow_integration_key, paynow_email,
			paynow_result_url, paynow_return_url, payment_mode,
			payment_description, created_at, updated_at
		)
		SELECT
			id, display_name, enabled, zoho_organization_id, zoho_api_domain,
			zoho_accounts_domain, zoho_client_id, zoho_client_secret, zoho_refresh_token,
			zoho_access_token, zoho_token_expires_at, zoho_last_refresh_at,
			paynow_integration_id, paynow_integration_key, paynow_email,
			paynow_result_url, paynow_return_url, payment_mode,
			payment_description, created_at, updated_at
		FROM clients;

		DROP TABLE clients;
		ALTER TABLE clients_new RENAME TO clients;
		"""
	)
	connection.execute("PRAGMA foreign_keys = ON")


def add_missing_client_columns(connection):
	columns = [row[1] for row in connection.execute("PRAGMA table_info(clients)").fetchall()]
	if "zoho_client_secret" not in columns:
		connection.execute("ALTER TABLE clients ADD COLUMN zoho_client_secret TEXT")


if __name__ == "__main__":
	main()
