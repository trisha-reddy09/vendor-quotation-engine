-- 008: user accounts for authentication and role-based access control (RBAC)
CREATE TABLE IF NOT EXISTS users (
    id             SERIAL PRIMARY KEY,
    email          VARCHAR(255) NOT NULL,
    full_name      VARCHAR(120) NOT NULL,
    password_hash  VARCHAR(255) NOT NULL,          -- pbkdf2_sha256$iterations$salt$hash, never the password
    role           VARCHAR(20)  NOT NULL
                   CHECK (role IN ('admin', 'procurement', 'sales', 'executive')),
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login_at  TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email ON users (LOWER(email));

-- Who saved an AI extraction / awarded an RFQ (filled in from the logged-in user).
ALTER TABLE extraction_logs ADD COLUMN IF NOT EXISTS saved_by INTEGER REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE rfqs            ADD COLUMN IF NOT EXISTS awarded_by INTEGER REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE rfqs            ADD COLUMN IF NOT EXISTS awarded_at TIMESTAMP;
