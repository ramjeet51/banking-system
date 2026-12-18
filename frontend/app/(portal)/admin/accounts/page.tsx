"use client";
import { DataTable } from "@/components/data-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Account } from "@/types";
import { label, money } from "@/utils/format";

export default function AdminAccounts() {
  const { data, isLoading, isError } = useApi<Account[]>("/admin/accounts");
  const action = useAction("Account updated");
  const button = (id: number, name: string) => (
    <Button size="sm" variant="outline" onClick={() => {
      const reason = window.prompt(`Reason to ${name} this account`);
      if (reason !== null) action.mutate({ url: `/admin/accounts/${id}/${name}`, body: { reason } });
    }}>{label(name)}</Button>
  );
  return (
    <>
      <PageHeader title="Accounts" description="Frozen accounts can receive money. Blocked accounts cannot move money at all." />
      <DataTable rows={data} loading={isLoading} error={isError} search={(a) => `${a.account_number} ${a.status} ${a.account_type}`} columns={[
        { header: "Number", cell: (a) => <span className="font-mono">{a.account_number}</span> },
        { header: "Type", cell: (a) => label(a.account_type) },
        { header: "Customer", cell: (a) => a.customer_id },
        { header: "Balance", cell: (a) => money(a.balance) },
        { header: "Status", cell: (a) => <Badge value={a.status} /> },
        { header: "Actions", cell: (a) => <div className="flex gap-2">
          {a.status === "active" && button(a.id, "freeze")}
          {a.status === "frozen" && button(a.id, "unfreeze")}
          {(a.status === "active" || a.status === "frozen") && button(a.id, "block")}
          {a.status === "blocked" && button(a.id, "unblock")}
        </div> },
      ]} />
    </>
  );
}
