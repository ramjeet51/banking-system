# System architecture

```mermaid
flowchart LR
    B[Browser] -->|HTTP/S| N[Nginx]
    N -->|/| W[Next.js]
    N -->|/api| A[FastAPI]
    A --> P[(PostgreSQL)]
    A --> R[(Redis: rate limits, OTP, queue)]
    R --> Q[RQ worker: email and SMS]
    S[Scheduler: transfers, settlement, FD maturity] --> P
    A --> F[(Encrypted uploads volume)]
```

## Backend layers

| Layer | Folder | Responsibility |
|---|---|---|
| Controllers | `app/controllers` | HTTP, validation, role guard. No business rules. |
| Services | `app/services`, `app/auth` | Business rules and transaction boundaries. |
| Repositories | `app/repositories` | Queries and row locking. |
| Models | `app/models` | Entities and their invariants. |
| Schemas | `app/schemas` | Pydantic request and response contracts. |

Dependencies are injected with FastAPI `Depends`: `service(SomeService)` builds a service per request
from the database session and request context.

## OOP map

| Principle | Where |
|---|---|
| Encapsulation | `Account._balance` changes only through `credit()`, `debit()`, `release()`. |
| Inheritance | `User → Customer, Employee → Admin`; `Account → Savings, Current, FixedDeposit`; `Card → Debit, Credit`; `Loan → Personal, Home, Vehicle, Education`. |
| Polymorphism | `Account.spendable()`, `User.permissions()`, `Card.available()`, `NotificationChannel.send()`, `FraudRule.check()`, `StatementExporter.export()`, `PaymentRail.settle()`. |
| Abstraction | `User`, `Account`, `Card`, `Loan` cannot be instantiated as concrete records; `BaseRepository`, `BaseService` share behaviour. |

`Bank` (`services/bank.py`) owns identity, numbering, the business calendar and adjustable policy.

## How money moves

```mermaid
sequenceDiagram
    participant C as Controller
    participant S as TransactionService
    participant DB as PostgreSQL
    C->>S: transfer(amount, idempotency key)
    S->>DB: SELECT accounts FOR UPDATE (in id order)
    S->>S: replay check, daily limit, account rules
    S->>DB: debit, credit, ledger row
    S->>DB: notification, fraud alert, audit row
    S->>DB: COMMIT
    S-->>S: after commit, queue email and SMS
```

- Row locks prevent concurrent overdrafts; ordered locking avoids deadlocks between transfers.
- External transfers debit immediately and stay `processing` until the rail settles. A failure posts a reversal including the fee.
- Scheduled transfers are claimed with `SKIP LOCKED` and carry their own idempotency key.

## Frontend

- App Router with a `(public)` and a `(portal)` route group.
- React Query holds server data; Zustand holds only the in-memory access token and user.
- Axios refreshes the token once on 401, serialised across tabs.
- UI components follow the ShadCN pattern (Radix + CVA + Tailwind) and live in `components/ui`.

## Scaling

The API is stateless, so add replicas behind Nginx. For more than one host, move uploads to object storage
and use managed PostgreSQL and Redis. Several scheduler instances are safe.
