CREATE TABLE users (
  id            uuid PRIMARY KEY,
  email         text NOT NULL,
  created_at    timestamptz NOT NULL DEFAULT now()
);

-- Backstop for the uniqueness check in changeEmail.ts: even if two
-- confirmations race, only one can land.
CREATE UNIQUE INDEX users_email_key ON users (lower(email));

CREATE TABLE pending_email_changes (
  id            uuid PRIMARY KEY,
  user_id       uuid NOT NULL REFERENCES users (id),
  new_email     text NOT NULL,
  token_hash    text NOT NULL UNIQUE,
  expires_at    timestamptz NOT NULL,
  confirmed_at  timestamptz
);
