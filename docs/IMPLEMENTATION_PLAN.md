# Step-by-step implementation plan

## Delivered in this repository
1. Configuration, database, domain models and migrations
2. Authentication, sessions, OTP, 2FA and RBAC
3. KYC, accounts, ledger, transfers, beneficiaries, scheduling
4. Loans, cards, notifications, statements
5. Employee and admin workflows, audit, fraud alerts
6. Frontend for public, customer, employee and admin pages
7. Docker, Nginx, CI example, documentation

## Next, in order
1. **Deploy to staging** and run `docker compose up` end to end; fix anything environment-specific.
2. **Harden:** mandatory staff 2FA, maker-checker for loans and large actions, CSP, upload scanning.
3. **Integrate providers:** payment rail (implement `PaymentRail`), SMS, email domain, KYC verification.
4. **Reconciliation:** nightly job comparing each balance with its ledger, with alerting.
5. **Observability:** structured logs, metrics, error tracking, off-server audit copies.
6. **Quality:** frontend component tests, browser tests in CI, load tests.
7. **Product:** interest accrual, loan auto-debit and prepayment, emailed monthly statements.
8. **Compliance review and penetration test** before any real customer.
