import csv
import io
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import get_settings
from app.core.exceptions import BusinessRuleError
from app.repositories.repositories import AccountRepository, TransactionRepository
from app.services.base import BaseService


@dataclass
class Line:
    date: str
    reference: str
    description: str
    debit: Decimal | None
    credit: Decimal | None
    balance: Decimal


@dataclass
class Statement:
    bank: str
    currency: str
    holder: str
    account_number: str
    start: date
    end: date
    opening: Decimal
    closing: Decimal
    lines: list[Line]


class StatementExporter(ABC):
    media_type: str
    extension: str

    @abstractmethod
    def export(self, statement: Statement) -> bytes: ...


class CsvExporter(StatementExporter):
    media_type, extension = "text/csv", "csv"

    @staticmethod
    def safe(text: str) -> str:
        """Stop spreadsheet formula injection."""
        return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

    def export(self, statement: Statement) -> bytes:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["Date", "Reference", "Description", "Debit", "Credit", "Balance"])
        for line in statement.lines:
            writer.writerow([line.date, line.reference, self.safe(line.description),
                             line.debit or "", line.credit or "", line.balance])
        return buffer.getvalue().encode("utf-8-sig")


class PdfExporter(StatementExporter):
    media_type, extension = "application/pdf", "pdf"

    def export(self, s: Statement) -> bytes:
        buffer = io.BytesIO()
        styles = getSampleStyleSheet()
        cell = styles["BodyText"].clone("cell", fontSize=8, leading=10)
        rows = [["Date", "Reference", "Description", "Debit", "Credit", "Balance"]]
        for item in s.lines:
            rows.append([item.date, Paragraph(item.reference, cell),
                         Paragraph(escape(item.description), cell),
                         f"{item.debit:,.2f}" if item.debit else "",
                         f"{item.credit:,.2f}" if item.credit else "", f"{item.balance:,.2f}"])
        table = Table(rows, colWidths=[58, 112, 143, 70, 70, 75], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2a4a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8), ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")])]))
        story = [
            Paragraph(f"{escape(s.bank)} - Account Statement", styles["Title"]),
            Paragraph(f"{escape(s.holder)} | Account {s.account_number}", styles["Normal"]),
            Paragraph(f"Period {s.start} to {s.end} | Currency {s.currency}", styles["Normal"]),
            Paragraph(f"Opening {s.opening:,.2f} | Closing {s.closing:,.2f}", styles["Normal"]),
            Spacer(1, 12), table]
        SimpleDocTemplate(buffer, pagesize=A4, leftMargin=30, rightMargin=30).build(story)
        return buffer.getvalue()


EXPORTERS: dict[str, type[StatementExporter]] = {"pdf": PdfExporter, "csv": CsvExporter}


class StatementService(BaseService):
    def build(self, customer, account_id: int, start: date, end: date) -> Statement:
        if start > end or (end - start).days > 366:
            raise BusinessRuleError("Choose a valid range of at most one year")
        account = AccountRepository(self.db).require_owned(account_id, customer.id)
        repo = TransactionRepository(self.db)
        lower, upper = self.bank.day_bounds(start, end)
        opening = repo.balance_before(account.id, lower)
        lines, balance = [], opening
        for txn in repo.ledger(account.id, lower, upper):
            outgoing = txn.debit_account_id == account.id
            balance = txn.debit_balance_after if outgoing else txn.credit_balance_after
            lines.append(Line(
                date=txn.created_at.astimezone(self.bank.tz).date().isoformat(),
                reference=txn.reference, description=txn.description,
                debit=txn.amount if outgoing else None,
                credit=None if outgoing else txn.amount, balance=balance))
        return Statement(self.bank.name, get_settings().CURRENCY, customer.full_name,
                         account.account_number, start, end, opening, balance, lines)
