export type Role = "customer" | "employee" | "admin";

export interface User {
  id: number; role: Role; email: string; phone: string; full_name: string;
  is_active: boolean; totp_enabled: boolean; created_at: string;
  dob?: string | null; address?: string | null; kyc_status?: string | null;
  kyc_note?: string | null; national_id_last4?: string | null;
}
export interface TokenResponse {
  access_token: string | null; mfa_required: boolean; mfa_token: string | null; user: User | null;
}
export interface Account {
  id: number; account_number: string; account_type: "savings" | "current" | "fixed_deposit";
  status: string; balance: string; available_balance: string; customer_id: number;
  created_at: string; maturity_date: string | null; interest_rate: string | null;
  term_months: number | null;
}
export interface Transaction {
  id: number; reference: string; type: string; status: string; amount: string;
  debit_account_id: number | null; credit_account_id: number | null; description: string;
  external_name: string | null; failure_reason: string | null; created_at: string;
}
export interface Beneficiary {
  id: number; customer_id: number; nickname: string; holder_name: string;
  account_number: string; ifsc: string; bank_name: string; status: string;
}
export interface Loan {
  id: number; loan_type: string; customer_id: number; principal: string; annual_rate: string;
  tenure_months: number; emi: string; outstanding: string; paid_installments: number;
  purpose: string; status: string; review_note: string | null; created_at: string;
}
export interface Card {
  id: number; customer_id: number; card_type: "debit" | "credit"; last4: string; expiry: string;
  status: string; block_reason: string | null; credit_limit: string; outstanding: string;
}
export interface Notification {
  id: number; category: string; title: string; message: string; is_read: boolean;
  created_at: string;
}
export interface Ticket {
  id: number; customer_id: number | null; contact_email: string; subject: string;
  message: string; reply: string | null; status: string; created_at: string;
}
export interface Schedule {
  id: number; beneficiary_id: number; source_account_id: number; amount: string;
  frequency: string; next_run_at: string; remaining_runs: number; status: string;
  last_error: string | null;
}
export interface DocumentMeta { id: number; kind: string; filename: string; created_at: string }
export interface Session {
  id: string; user_agent: string; ip_address: string; created_at: string; current: boolean;
}
export interface AuditLog {
  id: number; actor_id: number | null; action: string; entity: string; entity_id: string;
  ip_address: string | null; created_at: string;
}
export interface FraudAlert {
  id: number; customer_id: number; rule: string; severity: string; detail: string;
  created_at: string;
}
export interface Page<T> { items: T[]; total: number; page: number; size: number }
export interface CustomerDashboard {
  total_balance: string; accounts: Account[]; recent: Transaction[];
  cash_flow: { month: string; income: string; expense: string }[];
  cards: Card[]; loans: Loan[]; unread_notifications: number;
}
export interface AdminDashboard {
  total_users: number; total_accounts: number; total_holdings: string;
  open_fraud_alerts: number; transactions_today: number;
  series: { date: string; count: number; volume: string; revenue: string }[];
  recent_activity: AuditLog[];
}
