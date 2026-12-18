"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { inputClass } from "@/components/form";
import { Pager } from "@/components/pager";
import { PageHeader } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";
import type { AuditLog, Page } from "@/types";
import { dateTime, label } from "@/utils/format";

export default function Logs() {
  const [page, setPage] = React.useState(1);
  const [action, setAction] = React.useState("");
  const { data, isLoading, isError } = useApi<Page<AuditLog>>(`/admin/audit-logs?${new URLSearchParams({ page: String(page), ...(action && { action }) })}`);
  return (
    <>
      <PageHeader title="Audit logs" />
      <DataTable rows={data?.items} loading={isLoading} error={isError}
        toolbar={<input aria-label="Filter by action" placeholder="Filter by action, e.g. auth.login" value={action} className={`${inputClass} flex-1`}
          onChange={(e) => { setAction(e.target.value); setPage(1); }} />}
        columns={[
          { header: "When", cell: (a) => dateTime(a.created_at) },
          { header: "Action", cell: (a) => label(a.action) },
          { header: "Actor", cell: (a) => a.actor_id ?? "System" },
          { header: "Target", cell: (a) => `${a.entity} ${a.entity_id.slice(0, 8)}` },
          { header: "IP", cell: (a) => a.ip_address },
        ]} />
      <Pager page={page} size={25} total={data?.total} onChange={setPage} />
    </>
  );
}
