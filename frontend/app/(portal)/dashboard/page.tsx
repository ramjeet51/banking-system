"use client";
import { Bell, CreditCard, Landmark, Wallet } from "lucide-react";
import Link from "next/link";
import { CashFlowChart } from "@/components/charts";
import { DataTable } from "@/components/data-table";
import { transactionColumns } from "@/components/transaction-columns";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader, Stat } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";
import { useAuth } from "@/store/auth";
import type { CustomerDashboard } from "@/types";
import { label, money } from "@/utils/format";

export default function Dashboard() {
  const user = useAuth((s) => s.user);
  const { data, isLoading, isError } = useApi<CustomerDashboard>("/dashboard");
  return (
    <>
      <PageHeader title={`Hello, ${user?.full_name.split(" ")[0]}`} description="Your money at a glance"
        actions={<Button asChild><Link href="/transfer">Transfer money</Link></Button>} />
      {user?.kyc_status !== "verified" && (
        <Card className="mb-4 border-amber-500/50">
          Verification status: <Badge value={user?.kyc_status ?? "not_submitted"} />{" "}
          <Link href="/settings" className="ml-2 text-sm font-semibold text-primary">Complete KYC in Settings</Link>
        </Card>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat title="Total balance" icon={Wallet} value={data && money(data.total_balance)} />
        <Stat title="Accounts" icon={Landmark} index={1} value={data?.accounts.length} />
        <Stat title="Cards" icon={CreditCard} index={2} value={data?.cards.length} />
        <Stat title="Unread alerts" icon={Bell} index={3} value={data?.unread_notifications} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardTitle>Cash flow, last 6 months</CardTitle>
          {data ? <CashFlowChart data={data.cash_flow} /> : <Skeleton className="h-64" />}
        </Card>
        <div className="grid content-start gap-4">
          <Card>
            <CardTitle>Card summary</CardTitle>
            {data?.cards.map((c) => (
              <p key={c.id} className="mb-2 flex justify-between text-sm">
                <span>{label(c.card_type)} •••• {c.last4}</span><Badge value={c.status} />
              </p>
            ))}
            {data?.cards.length === 0 && <p className="text-sm text-muted-foreground">No cards yet</p>}
          </Card>
          <Card>
            <CardTitle>Loan summary</CardTitle>
            {data?.loans.map((l) => (
              <p key={l.id} className="mb-2 flex justify-between gap-2 text-sm">
                <span>{label(l.loan_type)} · {money(l.status === "active" ? l.outstanding : l.principal)}</span><Badge value={l.status} />
              </p>
            ))}
            {data?.loans.length === 0 && <p className="text-sm text-muted-foreground">No loans</p>}
          </Card>
        </div>
      </div>
      <h2 className="mb-3 mt-8 font-bold">Recent transactions</h2>
      <DataTable rows={data?.recent} loading={isLoading} error={isError} columns={transactionColumns} />
    </>
  );
}
