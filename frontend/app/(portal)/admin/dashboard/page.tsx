"use client";
import { Activity, ArrowLeftRight, ShieldAlert, Users, Wallet } from "lucide-react";
import { TrendChart } from "@/components/charts";
import { DataTable } from "@/components/data-table";
import { Card, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader, Stat } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";
import type { AdminDashboard } from "@/types";
import { dateTime, label, money } from "@/utils/format";

export default function AdminHome() {
  const { data, isLoading, isError } = useApi<AdminDashboard>("/admin/dashboard");
  return (
    <>
      <PageHeader title="Bank overview" description="Last 14 days" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Stat title="Total users" icon={Users} value={data?.total_users} />
        <Stat title="Total accounts" icon={Wallet} index={1} value={data?.total_accounts} />
        <Stat title="Transactions today" icon={ArrowLeftRight} index={2} value={data?.transactions_today} />
        <Stat title="Fraud alerts" icon={ShieldAlert} index={3} value={data?.open_fraud_alerts} />
        <Stat title="Funds held" icon={Activity} index={4} value={data && money(data.total_holdings)} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card><CardTitle>Daily transactions</CardTitle>{data ? <TrendChart data={data.series} field="count" /> : <Skeleton className="h-60" />}</Card>
        <Card><CardTitle>Revenue (fees and interest)</CardTitle>{data ? <TrendChart data={data.series} field="revenue" currency /> : <Skeleton className="h-60" />}</Card>
      </div>
      <h2 className="mb-3 mt-8 font-bold">Recent activity</h2>
      <DataTable rows={data?.recent_activity} loading={isLoading} error={isError} columns={[
        { header: "When", cell: (a) => dateTime(a.created_at) },
        { header: "Action", cell: (a) => label(a.action) },
        { header: "Actor", cell: (a) => a.actor_id ?? "System" },
        { header: "Target", cell: (a) => `${a.entity} ${a.entity_id.slice(0, 8)}` },
      ]} />
    </>
  );
}
