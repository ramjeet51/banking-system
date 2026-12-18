"use client";
import { Banknote, CreditCard, LifeBuoy, UserCheck, UserPlus, Users, Wallet } from "lucide-react";
import { PageHeader, Stat } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";

export default function EmployeeDashboard() {
  const { data } = useApi<Record<string, number>>("/staff/dashboard");
  const items = [["KYC to verify", "pending_kyc", UserCheck], ["Accounts to approve", "pending_accounts", Wallet],
    ["Beneficiaries to approve", "pending_beneficiaries", Users], ["Card requests", "pending_cards", CreditCard],
    ["Loan reviews", "loan_reviews", Banknote], ["Open issues", "open_tickets", LifeBuoy],
    ["New customers (7 days)", "new_customers", UserPlus]] as const;
  return (
    <>
      <PageHeader title="Work queue" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {items.map(([title, key, icon], i) => <Stat key={key} title={title} icon={icon} index={i} value={data?.[key]} />)}
      </div>
    </>
  );
}
