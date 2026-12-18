"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Beneficiary } from "@/types";

export default function Beneficiaries() {
  const { data, isLoading, isError } = useApi<Beneficiary[]>("/beneficiaries");
  const save = useAction("Saved. New or changed details are reviewed before use.");
  const remove = useAction("Beneficiary removed");
  const [editing, setEditing] = React.useState<Beneficiary | "new" | null>(null);
  const current = editing && editing !== "new" ? editing : undefined;
  return (
    <>
      <PageHeader title="Beneficiaries" actions={<Button onClick={() => setEditing("new")}>Add beneficiary</Button>} />
      <Modal title={current ? "Edit beneficiary" : "Add beneficiary"} open={!!editing} onOpenChange={(o) => !o && setEditing(null)}>
        <ApiForm key={current?.id ?? "new"} submit="Save" pending={save.isPending}
          fields={[{ name: "nickname", label: "Nickname", defaultValue: current?.nickname },
            { name: "holder_name", label: "Account holder", defaultValue: current?.holder_name },
            { name: "account_number", label: "Account number", defaultValue: current?.account_number },
            { name: "ifsc", label: "IFSC code", defaultValue: current?.ifsc },
            { name: "bank_name", label: "Bank name", defaultValue: current?.bank_name }]}
          onSubmit={(body) => save.mutate(current ? { method: "put", url: `/beneficiaries/${current.id}`, body } : { url: "/beneficiaries", body },
            { onSuccess: () => setEditing(null) })} />
      </Modal>
      <DataTable rows={data} loading={isLoading} error={isError} search={(b) => `${b.nickname} ${b.holder_name} ${b.bank_name}`} columns={[
        { header: "Nickname", cell: (b) => <b>{b.nickname}</b> },
        { header: "Holder", cell: (b) => b.holder_name },
        { header: "Account", cell: (b) => <span className="font-mono">{b.account_number}</span> },
        { header: "Bank", cell: (b) => `${b.bank_name} (${b.ifsc})` },
        { header: "Status", cell: (b) => <Badge value={b.status} /> },
        { header: "", cell: (b) => <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={() => setEditing(b)}>Edit</Button>
          <Button size="sm" variant="destructive" onClick={() => window.confirm("Delete this beneficiary and its schedules?") && remove.mutate({ method: "delete", url: `/beneficiaries/${b.id}` })}>Delete</Button>
        </div> },
      ]} />
    </>
  );
}
