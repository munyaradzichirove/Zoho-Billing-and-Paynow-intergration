PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clients (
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

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL,
    transaction_id TEXT NOT NULL UNIQUE,
    paynow_reference TEXT,
    poll_url TEXT,
    guid TEXT,

    zoho_invoice_number TEXT,
    zoho_invoice_id TEXT,
    zoho_customer_id TEXT,
    zoho_payment_id TEXT,

    customer_name TEXT,
    phone_number TEXT,
    currency TEXT,
    amount REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Initiated',
    zoho_sync_status TEXT,
    zoho_error TEXT,
    raw_trigger_payload TEXT,
    raw_webhook_payload TEXT,

    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_transactions_client_id ON transactions(client_id);
CREATE INDEX IF NOT EXISTS idx_transactions_transaction_id ON transactions(transaction_id);
CREATE INDEX IF NOT EXISTS idx_transactions_zoho_invoice_number ON transactions(zoho_invoice_number);
