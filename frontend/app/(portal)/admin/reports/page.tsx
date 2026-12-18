"use client";
import * as React from "react";
import { toast } from "sonner";
import { TrendChart } from "@/components/charts";
import { ApiForm } from "@/components/form";
import { Card, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";
import { download, errorMessage } from "@/services/api";
import type { AdminDashboard } from "@/types";

export default function Reports() {
  const { data } = useApi<AdminDashboard>("/admin/dashboard?days=90");
  const today = new Date().toISOString().slice(0, 10);
  return (
    <>
      <PageHeader title="Reports and analytics" />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="lg:col-span-2"><CardTitle>Transaction volume, 90 days</CardTitle>
          {data ? <TrendChart data={data.series} field="volume" currency /> : <Skeleton className="h-60" />}</Card>
        <Card><CardTitle>Export transactions (CSV)</CardTitle>
          <ApiForm submit="Download"
            fields={[{ name: "start", label: "From", type: "date", defaultValue: `${today.slice(0, 7)}-01` }, { name: "end", label: "To", type: "date", defaultValue: today }]}
            onSubmit={(v) => download(`/admin/reports/transactions.csv?start=${v.start}&end=${v.end}`, `transactions-${v.start}-${v.end}.csv`)
              .catch((e) => toast.error(errorMessage(e)))} />
        </Card>
      </div>
    </>
  );
}
