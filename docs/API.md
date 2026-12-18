# API reference

Base path `/api/v1`. Interactive Swagger UI: `/api/v1/docs`, ReDoc: `/api/v1/redoc` (when `ENABLE_DOCS=true`). Machine-readable spec: [openapi.json](openapi.json).

## Conventions

- Send `Authorization: Bearer <access token>`. Access tokens are short-lived.
- `POST /auth/refresh` uses the HttpOnly `refresh_token` cookie and needs `X-CSRF-Token` equal to the `csrf_token` cookie.
- Money is a decimal string with at most 2 places, e.g. `"1500.00"`.
- Send `Idempotency-Key` (8-64 characters) on deposit, withdraw and transfer so retries cannot post twice.
- Errors look like `{"code": "insufficient_funds", "message": "..."}` with status 401, 403, 404, 409, 422 or 429.

## Endpoints

### Authentication

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Register |
| POST | `/auth/verify-email` | Verify Email |
| POST | `/auth/resend-code` | Resend |
| POST | `/auth/login` | Login |
| POST | `/auth/login/2fa` | Login 2Fa |
| POST | `/auth/refresh` | Refresh |
| POST | `/auth/logout` | Logout |
| POST | `/auth/forgot-password` | Forgot |
| POST | `/auth/reset-password` | Reset |
| POST | `/auth/change-password` | Change Password |
| POST | `/auth/2fa/setup` | Setup 2Fa |
| POST | `/auth/2fa/enable` | Enable 2Fa |
| POST | `/auth/2fa/disable` | Disable 2Fa |
| GET | `/auth/sessions` | Sessions |
| DELETE | `/auth/sessions/{session_id}` | Revoke |

### Profile & Notifications

| Method | Path | Description |
|---|---|---|
| GET | `/me` | Profile |
| PUT | `/me` | Update Profile |
| GET | `/me/notifications` | Notifications |
| POST | `/me/notifications/read` | Read Notifications |

### Dashboard

| Method | Path | Description |
|---|---|---|
| GET | `/dashboard` | Dashboard |

### KYC

| Method | Path | Description |
|---|---|---|
| POST | `/kyc` | Submit Kyc |
| GET | `/documents` | Documents |
| POST | `/documents` | Upload |

### Accounts

| Method | Path | Description |
|---|---|---|
| GET | `/accounts` | List Accounts |
| POST | `/accounts` | Open Account |
| POST | `/accounts/fixed-deposit` | Open Fd |
| GET | `/accounts/{account_id}` | Account |
| POST | `/accounts/{account_id}/close` | Close Account |

### Transactions

| Method | Path | Description |
|---|---|---|
| GET | `/transactions` | Transactions |
| POST | `/transactions/deposit` | Deposit |
| POST | `/transactions/withdraw` | Withdraw |
| POST | `/transactions/transfer` | Transfer |
| GET | `/scheduled-transfers` | Schedules |
| POST | `/scheduled-transfers` | Schedule |
| DELETE | `/scheduled-transfers/{schedule_id}` | Cancel Schedule |

### Beneficiaries

| Method | Path | Description |
|---|---|---|
| GET | `/beneficiaries` | Beneficiaries |
| POST | `/beneficiaries` | Add Beneficiary |
| PUT | `/beneficiaries/{beneficiary_id}` | Update Beneficiary |
| DELETE | `/beneficiaries/{beneficiary_id}` | Delete Beneficiary |

### Loans

| Method | Path | Description |
|---|---|---|
| GET | `/loans` | Loans |
| POST | `/loans` | Apply Loan |
| GET | `/loans/{loan_id}/schedule` | Loan Schedule |
| POST | `/loans/{loan_id}/pay` | Pay Emi |

### Cards

| Method | Path | Description |
|---|---|---|
| GET | `/cards` | Cards |
| POST | `/cards` | Request Card |
| POST | `/cards/{card_id}/block` | Block Card |
| POST | `/cards/{card_id}/unblock` | Unblock Card |
| GET | `/cards/{card_id}/transactions` | Card Transactions |
| POST | `/cards/{card_id}/purchase` | Purchase |
| POST | `/cards/{card_id}/pay` | Pay Card |

### Statements

| Method | Path | Description |
|---|---|---|
| GET | `/statements/{account_id}` | Statement |

### Support

| Method | Path | Description |
|---|---|---|
| GET | `/tickets` | My Tickets |
| POST | `/tickets` | Open Ticket |

### Employee

| Method | Path | Description |
|---|---|---|
| GET | `/staff/dashboard` | Dashboard |
| GET | `/staff/customers` | Customers |
| POST | `/staff/customers/{customer_id}/kyc` | Review Kyc |
| GET | `/staff/customers/{customer_id}/documents` | Customer Documents |
| GET | `/staff/documents/{document_id}` | Download Document |
| GET | `/staff/accounts/pending` | Pending Accounts |
| POST | `/staff/accounts/{account_id}/decision` | Decide Account |
| GET | `/staff/beneficiaries/pending` | Pending Beneficiaries |
| POST | `/staff/beneficiaries/{beneficiary_id}/decision` | Decide Beneficiary |
| GET | `/staff/cards/pending` | Pending Cards |
| POST | `/staff/cards/{card_id}/decision` | Decide Card |
| POST | `/staff/cards/{card_id}/{action}` | Block Card |
| GET | `/staff/loans` | Loan Queue |
| GET | `/staff/loans/{loan_id}` | Loan Detail |
| POST | `/staff/loans/{loan_id}/review` | Start Review |
| POST | `/staff/loans/{loan_id}/decision` | Decide Loan |
| GET | `/staff/tickets` | Tickets |
| POST | `/staff/tickets/{ticket_id}/reply` | Reply |

### Admin

| Method | Path | Description |
|---|---|---|
| GET | `/admin/dashboard` | Dashboard |
| GET | `/admin/users` | Users |
| POST | `/admin/employees` | Create Employee |
| POST | `/admin/users/{user_id}/active` | Set Active |
| GET | `/admin/accounts` | Accounts |
| POST | `/admin/accounts/{account_id}/{action}` | Account Action |
| GET | `/admin/transactions` | Transactions |
| GET | `/admin/audit-logs` | Audit Logs |
| GET | `/admin/fraud-alerts` | Fraud Alerts |
| POST | `/admin/fraud-alerts/{alert_id}/resolve` | Resolve |
| GET | `/admin/settings` | Settings |
| PUT | `/admin/settings/{key}` | Update Setting |
| GET | `/admin/reports/transactions.csv` | Report |

### Public

| Method | Path | Description |
|---|---|---|
| POST | `/public/contact` | Contact |
| POST | `/public/emi` | Emi |
| GET | `/public/info` | Info |

### Health

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health |
