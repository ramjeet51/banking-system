from datetime import date

from app.core.exceptions import BusinessRuleError, ConflictError
from app.core.security import FieldCipher
from app.models import Customer, Document, Ticket, User
from app.models.enums import KycStatus, NotificationCategory, TicketStatus
from app.repositories.repositories import DocumentRepository, TicketRepository, UserRepository
from app.services.base import BaseService


class CustomerService(BaseService):
    def __init__(self, db, ctx=None):
        super().__init__(db, ctx)
        self.users = UserRepository(db)
        self.tickets = TicketRepository(db)

    def update_profile(self, user: User, full_name: str, phone: str, address: str | None) -> User:
        other = self.users.one(User.phone == phone)
        if other and other.id != user.id:
            raise ConflictError("Phone number is already in use")
        if isinstance(user, Customer):
            if user.kyc_status == KycStatus.VERIFIED and full_name != user.full_name:
                raise BusinessRuleError("Contact support to change a KYC-verified name")
            user.address = address
        user.full_name, user.phone = full_name, phone
        self.audit.record(user.id, "profile.updated", "user", user.id)
        self.commit()
        return user

    def submit_kyc(self, customer: Customer, dob: date, address: str, national_id: str) -> Customer:
        if customer.kyc_status == KycStatus.VERIFIED:
            raise ConflictError("KYC is already verified")
        age = (self.bank.today() - dob).days / 365.25
        if not 18 <= age <= 120:
            raise BusinessRuleError("Customers must be at least 18 years old")
        kinds = {d.kind for d in DocumentRepository(self.db).list(
            Document.customer_id == customer.id)}
        if "identity" not in kinds:
            raise BusinessRuleError("Upload an identity document first")
        customer.dob, customer.address = dob, address
        customer.national_id_enc = FieldCipher.encrypt(national_id)
        customer.national_id_last4 = national_id[-4:]
        customer.kyc_status, customer.kyc_note = KycStatus.PENDING, None
        self.audit.record(customer.id, "kyc.submitted", "user", customer.id)
        self.commit()
        return customer

    def review_kyc(self, staff_id: int, customer_id: int, approve: bool, note: str) -> Customer:
        customer = self.users.lock(customer_id)
        if not isinstance(customer, Customer) or customer.kyc_status != KycStatus.PENDING:
            raise ConflictError("No pending KYC for this customer")
        customer.kyc_status = KycStatus.VERIFIED if approve else KycStatus.REJECTED
        customer.kyc_note = note
        self.notifier.notify(customer, NotificationCategory.GENERAL, "KYC update",
                             f"Your verification was {customer.kyc_status.value}. {note}".strip())
        self.audit.record(staff_id, f"kyc.{customer.kyc_status.value}", "user", customer.id)
        self.commit()
        return customer

    # -- support tickets -------------------------------------------------------
    def open_ticket(self, subject: str, message: str, customer: Customer | None = None,
                    email: str | None = None) -> Ticket:
        ticket = self.tickets.add(Ticket(
            customer_id=customer.id if customer else None, subject=subject, message=message,
            contact_email=customer.email if customer else email))
        self.commit()
        return ticket

    def answer_ticket(self, staff_id: int, ticket_id: int, reply: str,
                      status: TicketStatus) -> Ticket:
        ticket = self.tickets.lock(ticket_id)
        ticket.reply, ticket.status, ticket.handled_by = reply, status, staff_id
        if ticket.customer:
            self.notifier.notify(ticket.customer, NotificationCategory.GENERAL,
                                 "Support reply", reply[:450])
        else:  # website enquiry: reply by email only
            self.db.info.setdefault("outbox", []).append(
                {"channel": "email", "to": ticket.contact_email,
                 "subject": f"Re: {ticket.subject}", "body": reply})
        self.audit.record(staff_id, "ticket.answered", "ticket", ticket.id)
        self.commit()
        return ticket
