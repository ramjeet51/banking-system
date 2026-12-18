# Database design

PostgreSQL 16, managed by Alembic (`backend/alembic/versions`). This file is generated from the ORM models.

## ER diagram

```mermaid
erDiagram
    users ||--o{ accounts : customer_id
    accounts o|--o{ accounts : funding_account_id
    users o|--o{ audit_logs : actor_id
    users ||--o{ beneficiaries : customer_id
    users ||--o{ notifications : user_id
    users ||--o{ sessions : user_id
    users o|--o{ system_settings : updated_by
    users o|--o{ tickets : customer_id
    users o|--o{ tickets : handled_by
    accounts ||--o{ cards : account_id
    users ||--o{ cards : customer_id
    accounts ||--o{ loans : account_id
    users ||--o{ loans : customer_id
    users o|--o{ loans : reviewed_by
    beneficiaries ||--o{ scheduled_transfers : beneficiary_id
    users ||--o{ scheduled_transfers : customer_id
    accounts ||--o{ scheduled_transfers : source_account_id
    users ||--o{ documents : customer_id
    loans o|--o{ documents : loan_id
    cards o|--o{ transactions : card_id
    accounts o|--o{ transactions : credit_account_id
    accounts o|--o{ transactions : debit_account_id
    users o|--o{ transactions : initiated_by
    loans o|--o{ transactions : loan_id
    users ||--o{ fraud_alerts : customer_id
    users o|--o{ fraud_alerts : resolved_by
    transactions o|--o{ fraud_alerts : transaction_id
    users {
        integer id PK
        enum role
        string email UK
        string phone UK
        string full_name
        string password_hash
        boolean is_active
        boolean email_verified
        text totp_secret_enc
        boolean totp_enabled
        integer failed_logins
        datetime locked_until
        datetime created_at
        datetime updated_at
        date dob
        string address
        text national_id_enc
        string national_id_last4
        enum kyc_status
        string kyc_note
    }
    accounts {
        integer id PK
        string account_number UK
        enum account_type
        integer customer_id FK
        enum status
        numeric balance
        numeric overdraft_limit
        numeric minimum_balance
        datetime created_at
        datetime updated_at
        integer term_months
        numeric interest_rate
        date maturity_date
        boolean interest_paid
        integer funding_account_id FK
    }
    audit_logs {
        integer id PK
        integer actor_id FK
        string action
        string entity
        string entity_id
        string ip_address
        json details
        datetime created_at
    }
    beneficiaries {
        integer id PK
        integer customer_id FK
        string nickname
        string holder_name
        string account_number
        string ifsc
        string bank_name
        enum status
        datetime verified_at
        datetime created_at
        datetime updated_at
    }
    notifications {
        integer id PK
        integer user_id FK
        enum category
        string title
        string message
        boolean is_read
        datetime created_at
    }
    sessions {
        string id PK
        integer user_id FK
        string refresh_hash UK
        string previous_refresh_hash
        string device_hash
        string user_agent
        string ip_address
        datetime expires_at
        datetime revoked_at
        datetime created_at
        datetime updated_at
    }
    system_settings {
        string key PK
        string value
        integer updated_by FK
        datetime created_at
        datetime updated_at
    }
    tickets {
        integer id PK
        integer customer_id FK
        string contact_email
        string subject
        text message
        text reply
        enum status
        integer handled_by FK
        datetime created_at
        datetime updated_at
    }
    cards {
        integer id PK
        enum card_type
        integer customer_id FK
        integer account_id FK
        text pan_enc
        string last4
        date expiry
        enum status
        string block_reason
        boolean blocked_by_bank
        numeric credit_limit
        numeric outstanding
        datetime created_at
        datetime updated_at
    }
    loans {
        integer id PK
        enum loan_type
        integer customer_id FK
        integer account_id FK
        numeric principal
        numeric annual_rate
        integer tenure_months
        numeric emi
        numeric outstanding
        integer paid_installments
        string purpose
        text monthly_income_enc
        enum status
        string review_note
        integer reviewed_by FK
        datetime disbursed_at
        datetime created_at
        datetime updated_at
    }
    scheduled_transfers {
        integer id PK
        integer customer_id FK
        integer source_account_id FK
        integer beneficiary_id FK
        numeric amount
        string description
        enum frequency
        datetime next_run_at
        integer remaining_runs
        enum status
        string last_error
        datetime created_at
        datetime updated_at
    }
    documents {
        integer id PK
        integer customer_id FK
        integer loan_id FK
        string kind
        string filename
        string content_type
        string storage_key UK
        datetime created_at
        datetime updated_at
    }
    transactions {
        integer id PK
        string reference UK
        enum type
        enum status
        numeric amount
        numeric revenue_amount
        integer debit_account_id FK
        integer credit_account_id FK
        numeric debit_balance_after
        numeric credit_balance_after
        string external_account
        string external_ifsc
        string external_name
        string description
        integer card_id FK
        integer loan_id FK
        integer initiated_by FK
        string idempotency_key
        string failure_reason
        datetime created_at
        datetime completed_at
    }
    fraud_alerts {
        integer id PK
        integer customer_id FK
        integer transaction_id FK
        string rule
        enum severity
        string detail
        boolean resolved
        integer resolved_by FK
        datetime created_at
    }
```

## Design decisions

- `users`, `accounts`, `loans` and `cards` use single-table inheritance with a discriminator column (`role`, `account_type`, `loan_type`, `card_type`).
- `transactions` is the ledger. Each row records the balance after it on each side, so statements are exact.
- `accounts.balance` is stored for speed and changed only under a row lock, in the same database transaction as its ledger row.
- Money is `NUMERIC(18,2)`; timestamps are `timestamptz` in UTC.
- `audit_logs` is append-only, enforced by a trigger (migration 0002).
- National ID, TOTP secret, card number and declared income are encrypted by the application. CVV is never stored.
- Deliberate denormalisation: balances, `loans.outstanding`, `cards.outstanding`.

## Relationships, indexes and constraints

### users

- Index `ix_users_role` (role)
- Unique (email)
- Unique (phone)

### accounts

- FK `customer_id` → `users.id`
- FK `funding_account_id` → `accounts.id`
- Index `ix_accounts_customer_id` (customer_id)
- Index `ix_accounts_maturity_date` (maturity_date)
- Index `ix_accounts_status` (status)
- Check `balance >= -overdraft_limit`
- Check `overdraft_limit >= 0`
- Unique (account_number)

### audit_logs

- FK `actor_id` → `users.id`
- Index `ix_audit_logs_action` (action)
- Index `ix_audit_logs_actor_id` (actor_id)
- Index `ix_audit_logs_created_at` (created_at)

### beneficiaries

- FK `customer_id` → `users.id`
- Index `ix_beneficiaries_customer_id` (customer_id)
- Index `ix_beneficiaries_status` (status)
- Unique (customer_id, account_number, ifsc)

### notifications

- FK `user_id` → `users.id`
- Index `ix_notifications_user_id` (user_id)

### sessions

- FK `user_id` → `users.id`
- Index `ix_sessions_previous_refresh_hash` (previous_refresh_hash)
- Index `ix_sessions_user_id` (user_id)
- Unique (refresh_hash)

### system_settings

- FK `updated_by` → `users.id`

### tickets

- FK `customer_id` → `users.id`
- FK `handled_by` → `users.id`
- Index `ix_tickets_customer_id` (customer_id)
- Index `ix_tickets_status` (status)

### cards

- FK `account_id` → `accounts.id`
- FK `customer_id` → `users.id`
- Index `ix_cards_customer_id` (customer_id)
- Index `ix_cards_status` (status)
- Check `outstanding >= 0`

### loans

- FK `account_id` → `accounts.id`
- FK `customer_id` → `users.id`
- FK `reviewed_by` → `users.id`
- Index `ix_loans_customer_id` (customer_id)
- Index `ix_loans_status` (status)
- Check `outstanding >= 0`
- Check `principal > 0`
- Check `tenure_months > 0`

### scheduled_transfers

- FK `beneficiary_id` → `beneficiaries.id`
- FK `customer_id` → `users.id`
- FK `source_account_id` → `accounts.id`
- Index `ix_scheduled_transfers_customer_id` (customer_id)
- Index `ix_scheduled_transfers_next_run_at` (next_run_at)
- Index `ix_scheduled_transfers_status` (status)
- Check `amount > 0`

### documents

- FK `customer_id` → `users.id`
- FK `loan_id` → `loans.id`
- Index `ix_documents_customer_id` (customer_id)
- Index `ix_documents_loan_id` (loan_id)
- Unique (storage_key)

### transactions

- FK `card_id` → `cards.id`
- FK `credit_account_id` → `accounts.id`
- FK `debit_account_id` → `accounts.id`
- FK `initiated_by` → `users.id`
- FK `loan_id` → `loans.id`
- Index `ix_transactions_card_id` (card_id)
- Index `ix_transactions_created_at` (created_at)
- Index `ix_transactions_credit_created` (credit_account_id, created_at)
- Index `ix_transactions_debit_created` (debit_account_id, created_at)
- Index `ix_transactions_loan_id` (loan_id)
- Index `ix_transactions_status` (status)
- Index `ix_transactions_type` (type)
- Check `amount > 0`
- Check `debit_account_id IS NOT NULL OR credit_account_id IS NOT NULL OR card_id IS NOT NULL`
- Unique (initiated_by, idempotency_key)
- Unique (reference)

### fraud_alerts

- FK `customer_id` → `users.id`
- FK `resolved_by` → `users.id`
- FK `transaction_id` → `transactions.id`
- Index `ix_fraud_alerts_customer_id` (customer_id)
- Index `ix_fraud_alerts_resolved` (resolved)
