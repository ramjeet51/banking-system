"use client";
import { DataTable } from "@/components/data-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { FraudAlert } from "@/types";
import { dateTime, label } from "@/utils/format";

export default function Fraud() {
  const { data, isLoading, isError } = useApi<FraudAlert[]>("/admin/fraud-alerts");
  const action = useAction("Alert resolved");
  return (
    <>
      <PageHeader title="Fraud monitoring" description="Alerts flag activity for review; they do not block it" />
      <DataTable rows={data} loading={isLoading} error={isError} empty="No open alerts" columns={[
        { header: "When", cell: (a) => dateTime(a.created_at) },
        { header: "Rule", cell: (a) => label(a.rule) },
        { header: "Severity", cell: (a) => <Badge value={a.severity} /> },
        { header: "Customer", cell: (a) => a.customer_id },
        { header: "Detail", cell: (a) => a.detail },
        { header: "", cell: (a) => <Button size="sm" variant="outline" onClick={() => action.mutate({ url: `/admin/fraud-alerts/${a.id}/resolve` })}>Resolve</Button> },
      ]} />
    </>
  );
}
