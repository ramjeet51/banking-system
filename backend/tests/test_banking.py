import csv
import io
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.database.session import get_engine, get_sessionmaker
from app.models import Account, ScheduledTransfer, Transaction
from app.services.transactions import TransactionService
from tests.conftest import API, make_customer


def balance(actor, account) -> Decimal:
    return Decimal(actor.get(f"/accounts/{account['id']}").json()["balance"])


def assert_ledger_matches():
    with get_sessionmaker()() as db:
        for account in db.scalars(select(Account)):
            total = Decimal(0)
            for txn in db.scalars(select(Transaction)):
                if txn.debit_account_id == account.id and txn.debit_balance_after is not None:
                    total -= txn.amount
                if txn.credit_account_id == account.id and txn.credit_balance_after is not None:
                    total += txn.amount
            assert total == account.balance, account.account_number


def add_payee(customer, employee, number, ifsc="NOVA0000001"):
    item = customer.ok(customer.post("/beneficiaries", {
        "nickname": "payee", "holder_name": "Ravi Kumar", "account_number": number,
        "ifsc": ifsc, "bank_name": "Some Bank"}))
    employee.ok(employee.post(f"/staff/beneficiaries/{item['id']}/decision", {"approve": True}))
    return item


def test_deposit_withdraw_and_insufficient_funds(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "1000.00")
    me.ok(me.post("/transactions/withdraw", {"account_id": account["id"], "amount": "250.50"}))
    r = me.post("/transactions/withdraw", {"account_id": account["id"], "amount": "5000"})
    assert r.status_code == 422 and r.json()["code"] == "insufficient_funds"
    assert balance(me, account) == Decimal("749.50")
    assert_ledger_matches()


@pytest.mark.parametrize("amount", ["0", "-5", "1.001", "abc"])
def test_bad_amounts_are_rejected(employee, amount):
    me, account = make_customer(employee, "a@example.com", "9111111112")
    r = me.post("/transactions/deposit", {"account_id": account["id"], "amount": amount})
    assert r.status_code == 422


def test_idempotency_key_prevents_double_posting(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "1000")
    body = {"account_id": account["id"], "amount": "100"}
    first = me.ok(me.post("/transactions/withdraw", body, key="abcdefgh-1"))
    second = me.ok(me.post("/transactions/withdraw", body, key="abcdefgh-1"))
    assert first["id"] == second["id"] and balance(me, account) == 900
    r = me.post("/transactions/withdraw", body | {"amount": "200"}, key="abcdefgh-1")
    assert r.status_code == 409


def test_concurrent_withdrawals_cannot_overdraw(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "500")
    body = {"account_id": account["id"], "amount": "100"}
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda _: me.post("/transactions/withdraw", body).status_code,
                              range(10)))
    assert codes.count(201) == 5 and codes.count(422) == 5
    assert balance(me, account) == 0
    assert_ledger_matches()


def test_internal_transfer_needs_verified_beneficiary(employee):
    a, acc_a = make_customer(employee, "a@example.com", "9111111112", "1000")
    b, acc_b = make_customer(employee, "b@example.com", "9111111113")
    item = a.ok(a.post("/beneficiaries", {
        "nickname": "b", "holder_name": "Bee Kumar", "account_number": acc_b["account_number"],
        "ifsc": "NOVA0000001", "bank_name": "Nova Bank"}))
    body = {"source_account_id": acc_a["id"], "amount": "300", "beneficiary_id": item["id"]}
    assert a.post("/transactions/transfer", body).status_code == 422
    employee.ok(employee.post(f"/staff/beneficiaries/{item['id']}/decision", {"approve": True}))
    a.ok(a.post("/transactions/transfer", body))
    assert balance(a, acc_a) == 700 and balance(b, acc_b) == 300
    assert_ledger_matches()


def test_daily_limit(employee):
    a, acc = make_customer(employee, "a@example.com", "9111111112", "900000")
    a.ok(a.post("/transactions/withdraw", {"account_id": acc["id"], "amount": "200000"}))
    r = a.post("/transactions/withdraw", {"account_id": acc["id"], "amount": "1"})
    assert r.status_code == 422 and "Daily" in r.json()["message"]


def test_customers_cannot_touch_each_others_data(employee):
    a, acc_a = make_customer(employee, "a@example.com", "9111111112", "1000")
    b, acc_b = make_customer(employee, "b@example.com", "9111111113")
    assert b.get(f"/accounts/{acc_a['id']}").status_code == 404
    r = b.post("/transactions/withdraw", {"account_id": acc_a["id"], "amount": "1"})
    assert r.status_code == 404
    r = b.post("/transactions/transfer", {"source_account_id": acc_a["id"], "amount": "1",
                                          "destination_account_id": acc_b["id"]})
    assert r.status_code == 404
    assert b.get(f"/statements/{acc_a['id']}?start=2026-01-01&end=2026-01-31").status_code == 404
    assert b.get("/transactions").json()["total"] == 0


def test_role_based_access(employee, admin):
    me, _ = make_customer(employee, "a@example.com", "9111111112")
    assert me.get("/staff/dashboard").status_code == 403
    assert me.get("/admin/dashboard").status_code == 403
    assert employee.get("/admin/dashboard").status_code == 403
    assert employee.get("/accounts").status_code == 403
    assert admin.get("/staff/dashboard").status_code == 200
    assert admin.get("/admin/dashboard").status_code == 200
    assert me.client.get(f"{API}/accounts").status_code == 401


def test_frozen_account_receives_but_cannot_send(employee, admin):
    me, account = make_customer(employee, "a@example.com", "9111111112", "100")
    admin.ok(admin.post(f"/admin/accounts/{account['id']}/freeze", {"reason": "check"}))
    body = {"account_id": account["id"], "amount": "10"}
    assert me.post("/transactions/withdraw", body).status_code == 422
    assert me.post("/transactions/deposit", body).status_code == 201


@pytest.mark.parametrize("number,final,expected", [
    ("123456789012", "completed", Decimal("895")),
    ("123456780000", "failed", Decimal("1000")),
])
def test_external_transfer_settlement_and_reversal(employee, number, final, expected):
    me, account = make_customer(employee, "a@example.com", "9111111112", "1000")
    payee = add_payee(me, employee, number, "HDFC0000123")
    txn = me.ok(me.post("/transactions/transfer", {
        "source_account_id": account["id"], "amount": "100", "beneficiary_id": payee["id"]}))
    assert txn["status"] == "processing" and balance(me, account) == 895  # includes fee
    with get_sessionmaker()() as db:
        assert TransactionService(db).settle_external() == 1
    rows = me.get("/transactions?type=external_transfer").json()["items"]
    assert rows[0]["status"] == final and balance(me, account) == expected
    assert_ledger_matches()


def test_scheduled_transfer_runs_once(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "1000")
    payee = add_payee(me, employee, "123456789012", "HDFC0000123")
    me.ok(me.post("/scheduled-transfers", {
        "source_account_id": account["id"], "beneficiary_id": payee["id"], "amount": "100",
        "frequency": "once", "start_at": "2099-01-01T10:00:00+05:30"}))
    with get_engine().begin() as c:
        c.execute(text("UPDATE scheduled_transfers SET next_run_at = now() - interval '1 min'"))
    with get_sessionmaker()() as db:
        assert TransactionService(db).run_due_schedules() == 1
        assert TransactionService(db).run_due_schedules() == 0
        assert db.scalar(select(ScheduledTransfer)).status.value == "completed"
    assert balance(me, account) == 895


def test_statement_running_balance_and_exports(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "1000")
    me.ok(me.post("/transactions/withdraw", {"account_id": account["id"], "amount": "100"}))
    url = f"/statements/{account['id']}?start=2020-01-01&end=2020-01-31&format=csv"
    assert me.get(url).status_code == 200
    today = me.get("/transactions").json()["items"][0]["created_at"][:10]
    query = f"/statements/{account['id']}?start={today}&end={today[:4]}-12-31"
    rows = list(csv.DictReader(io.StringIO(
        me.get(query + "&format=csv").content.decode("utf-8-sig"))))
    assert [r["Balance"] for r in rows] == ["1000.00", "900.00"]
    pdf = me.get(query + "&format=pdf")
    assert pdf.content.startswith(b"%PDF")


def test_fixed_deposit_open_and_early_close(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "5000")
    deposit = me.ok(me.post("/accounts/fixed-deposit", {
        "source_account_id": account["id"], "amount": "2000", "term_months": 12}))
    r = me.post("/transactions/withdraw", {"account_id": deposit["id"], "amount": "1"})
    assert r.status_code == 422
    me.ok(me.post(f"/accounts/{deposit['id']}/close"))
    assert balance(me, account) == 5000
    assert_ledger_matches()


def test_loan_lifecycle(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112")
    loan = me.ok(me.post("/loans", {
        "loan_type": "personal", "principal": "120000", "tenure_months": 12,
        "account_id": account["id"], "purpose": "Home renovation",
        "monthly_income": "80000"}))
    schedule = me.get(f"/loans/{loan['id']}/schedule").json()
    assert sum(Decimal(row["principal"]) for row in schedule) == Decimal("120000")

    employee.ok(employee.post(f"/staff/loans/{loan['id']}/review"))
    r = employee.post(f"/staff/loans/{loan['id']}/decision", {"approve": True})
    assert r.status_code == 422 and "income_proof" in r.json()["message"]
    me.ok(me.client.post(f"{API}/documents", headers=me.headers,
                         data={"kind": "income_proof", "loan_id": str(loan["id"])},
                         files={"file": ("pay.pdf", b"%PDF-1.4", "application/pdf")}))
    employee.ok(employee.post(f"/staff/loans/{loan['id']}/decision", {"approve": True}))
    assert balance(me, account) == 120000

    paid = me.ok(me.post(f"/loans/{loan['id']}/pay", {"account_id": account["id"]}))
    assert paid["paid_installments"] == 1
    assert Decimal(paid["outstanding"]) == Decimal(schedule[0]["balance"])
    r = employee.post(f"/staff/loans/{loan['id']}/decision", {"approve": True})
    assert r.status_code == 409  # cannot disburse twice
    assert_ledger_matches()


def test_cards(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "1000")
    debit = me.ok(me.post("/cards", {"card_type": "debit", "account_id": account["id"]}))
    me.ok(me.post(f"/cards/{debit['id']}/purchase", {"amount": "100", "merchant": "Cafe"}))
    assert balance(me, account) == 900

    credit = me.ok(me.post("/cards", {"card_type": "credit", "account_id": account["id"]}))
    employee.ok(employee.post(f"/staff/cards/{credit['id']}/decision", {"approve": True}))
    me.ok(me.post(f"/cards/{credit['id']}/purchase", {"amount": "400", "merchant": "Store"}))
    r = me.post(f"/cards/{credit['id']}/purchase", {"amount": "60000", "merchant": "Store"})
    assert r.status_code == 422
    me.ok(me.post(f"/cards/{credit['id']}/pay", {"account_id": account["id"], "amount": "400"}))
    assert balance(me, account) == 500

    employee.ok(employee.post(f"/staff/cards/{debit['id']}/block", {"reason": "fraud"}))
    assert me.post(f"/cards/{debit['id']}/unblock").status_code == 422
    assert "pan" not in str(me.get("/cards").json())
    assert_ledger_matches()


def test_upload_rejects_disguised_files(employee):
    me, _ = make_customer(employee, "a@example.com", "9111111112")
    r = me.client.post(f"{API}/documents", headers=me.headers, data={"kind": "identity"},
                       files={"file": ("x.pdf", b"<script>alert(1)</script>", "application/pdf")})
    assert r.status_code == 422


def test_audit_log_is_append_only_and_admin_views_work(employee, admin):
    me, _ = make_customer(employee, "a@example.com", "9111111112", "150000")
    with pytest.raises(DBAPIError):
        with get_engine().begin() as c:
            c.execute(text("DELETE FROM audit_logs"))
    assert admin.get("/admin/audit-logs").json()["total"] > 0
    assert admin.get("/admin/fraud-alerts").json()[0]["rule"] == "large_amount"
    data = admin.get("/admin/dashboard").json()
    assert data["transactions_today"] == 1 and Decimal(data["total_holdings"]) == 150000
    assert me.get("/dashboard").json()["total_balance"] == "150000.00"
    for path in ("/admin/users", "/admin/transactions", "/admin/settings", "/admin/accounts"):
        assert admin.get(path).status_code == 200, path


def test_cannot_close_account_while_a_transfer_is_settling(employee):
    me, account = make_customer(employee, "a@example.com", "9111111112", "105")
    payee = add_payee(me, employee, "123456780000", "HDFC0000123")
    me.ok(me.post("/transactions/transfer", {
        "source_account_id": account["id"], "amount": "100", "beneficiary_id": payee["id"]}))
    assert balance(me, account) == 0
    assert me.post(f"/accounts/{account['id']}/close").status_code == 422
