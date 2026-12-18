"use client";
import * as React from "react";
import { toast } from "sonner";
import { DataTable } from "@/components/data-table";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import { download, errorMessage } from "@/services/api";
import type { Account, Beneficiary, Card, DocumentMeta, User } from "@/types";
import { label } from "@/utils/format";

export default function Verification() {
  const customers = useApi<User[]>("/staff/customers?kyc=pending");
  const accounts = useApi<Account[]>("/staff/accounts/pending");
  const payees = useApi<Beneficiary[]>("/staff/beneficiaries/pending");
  const cards = useApi<Card[]>("/staff/cards/pending");
  const [selected, setSelected] = React.useState<User | null>(null);
  const documents = useApi<DocumentMeta[]>(selected ? `/staff/customers/${selected.id}/documents` : "", !!selected);
  const action = useAction("Decision recorded");

  const decide = (url: string) => (
    <div className="flex gap-2">
      <Button size="sm" onClick={() => action.mutate({ url, body: { approve: true } })}>Approve</Button>
      <Button size="sm" variant="destructive" onClick={() => {
        const note = window.prompt("Reason for rejection");
        if (note !== null) action.mutate({ url, body: { approve: false, note } });
      }}>Reject</Button>
    </div>
  );

  return (
    <>
      <PageHeader title="Verification" description="Review customers, accounts, payees and cards" />
      <h2 className="mb-3 font-bold">Customer KYC</h2>
      <DataTable rows={customers.data} loading={customers.isLoading} error={customers.isError} empty="No KYC waiting" columns={[
        { header: "Customer", cell: (c) => <><b>{c.full_name}</b><p className="text-xs text-muted-foreground">{c.email}</p></> },
        { header: "Born", cell: (c) => c.dob },
        { header: "Address", cell: (c) => c.address },
        { header: "ID", cell: (c) => `•••• ${c.national_id_last4}` },
        { header: "Documents", cell: (c) => <Button size="sm" variant="outline" onClick={() => setSelected(c)}>Review</Button> },
        { header: "Decision", cell: (c) => decide(`/staff/customers/${c.id}/kyc`) },
      ]} />
      <Modal title={`Documents: ${selected?.full_name ?? ""}`} open={!!selected} onOpenChange={(o) => !o && setSelected(null)}>
        {documents.data?.map((d) => (
          <div key={d.id} className="flex items-center justify-between border-b py-2 text-sm">
            <span>{label(d.kind)} · {d.filename}</span>
            <Button size="sm" variant="outline" onClick={() => download(`/staff/documents/${d.id}`, d.filename).catch((e) => toast.error(errorMessage(e)))}>Download</Button>
          </div>
        ))}
      </Modal>
      <h2 className="mb-3 mt-8 font-bold">Account applications</h2>
      <DataTable rows={accounts.data} loading={accounts.isLoading} empty="No accounts waiting" columns={[
        { header: "Account", cell: (a) => a.account_number },
        { header: "Type", cell: (a) => label(a.account_type) },
        { header: "Customer ID", cell: (a) => a.customer_id },
        { header: "Decision", cell: (a) => decide(`/staff/accounts/${a.id}/decision`) },
      ]} />
      <h2 className="mb-3 mt-8 font-bold">Beneficiaries</h2>
      <DataTable rows={payees.data} loading={payees.isLoading} empty="No beneficiaries waiting" columns={[
        { header: "Holder", cell: (b) => b.holder_name },
        { header: "Account", cell: (b) => `${b.account_number} · ${b.ifsc}` },
        { header: "Bank", cell: (b) => b.bank_name },
        { header: "Customer ID", cell: (b) => b.customer_id },
        { header: "Decision", cell: (b) => decide(`/staff/beneficiaries/${b.id}/decision`) },
      ]} />
      <h2 className="mb-3 mt-8 font-bold">Credit card requests</h2>
      <DataTable rows={cards.data} loading={cards.isLoading} empty="No card requests" columns={[
        { header: "Card", cell: (c) => `•••• ${c.last4}` },
        { header: "Customer ID", cell: (c) => c.customer_id },
        { header: "Decision", cell: (c) => decide(`/staff/cards/${c.id}/decision`) },
      ]} />
    </>
  );
}
