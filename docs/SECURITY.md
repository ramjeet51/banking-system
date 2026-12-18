# Security and limitations

## Implemented
- bcrypt password hashing, lockout, generic login errors
- Short-lived access tokens held in memory; rotating refresh tokens (hashed) in HttpOnly SameSite=Strict cookies, with reuse detection
- Signed double-submit CSRF token on cookie-authenticated refresh
- TOTP two-factor authentication, email OTP, device tracking, session revocation
- Role checks on the server for every request; customers can only reach their own records
- Redis rate limiting, plus an Nginx limit on credential endpoints
- Input validation, API security headers, upload type check by content
- Field and file encryption, masked card numbers, no CVV
- Append-only audit log, fraud alert rules, idempotent money operations

## Not included: address before real use
- **No real payment rail, card network or deposit source.** These are simulated.
- No external penetration test or regulatory compliance work (RBI, PCI DSS, data protection law).
- Two-factor is optional, including for staff and admins. Require it for them.
- No maker-checker: one employee can review and approve a loan.
- Fraud rules only raise alerts. They do not hold payments.
- No Content-Security-Policy on the web pages (the API has one).
- No malware scanning of uploads.
- Database owners can disable the audit trigger; ship logs to separate storage.
- Secrets are in `.env` files; use a secrets manager in production.
- Registration reveals whether an email or phone is already registered.

## Functional limits
- No savings-account interest accrual or overdraft interest.
- Loans: EMI is paid manually; no auto-debit, late fees or prepayment.
- Statements are generated on demand (up to one year); none are emailed automatically.
- "Manage customers" for admins means viewing, enabling and disabling.
