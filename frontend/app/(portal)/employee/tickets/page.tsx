"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Ticket } from "@/types";

export default function Tickets() {
  const { data, isLoading, isError } = useApi<Ticket[]>("/staff/tickets");
  const [selected, setSelected] = React.useState<Ticket | null>(null);
  const action = useAction("Reply sent");
  return (
    <>
      <PageHeader title="Customer issues" />
      <DataTable rows={data} loading={isLoading} error={isError} search={(t) => `${t.subject} ${t.contact_email}`} columns={[
        { header: "From", cell: (t) => t.contact_email },
        { header: "Subject", cell: (t) => t.subject },
        { header: "Status", cell: (t) => <Badge value={t.status} /> },
        { header: "", cell: (t) => <Button size="sm" variant="outline" onClick={() => setSelected(t)}>Open</Button> },
      ]} />
      <Modal title={selected?.subject ?? ""} open={!!selected} onOpenChange={(o) => !o && setSelected(null)}>
        <p className="mb-3 whitespace-pre-wrap text-sm">{selected?.message}</p>
        <ApiForm submit="Send reply" pending={action.isPending}
          fields={[{ name: "reply", label: "Reply", type: "textarea", defaultValue: selected?.reply ?? "" },
            { name: "status", label: "Status", type: "select", options: [{ value: "resolved", label: "Resolved" }, { value: "in_progress", label: "In progress" }] }]}
          onSubmit={(body) => selected && action.mutate({ url: `/staff/tickets/${selected.id}/reply`, body }, { onSuccess: () => setSelected(null) })} />
      </Modal>
    </>
  );
}
