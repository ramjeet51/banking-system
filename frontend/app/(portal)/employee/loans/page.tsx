"use client";
import * as React from "react";
import { toast } from "sonner";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import { download, errorMessage } from "@/services/api";
import type { DocumentMeta, Loan, User } from "@/types";
import { label, money } from "@/utils/format";

interface Detail { customer: User; monthly_income: string; missing_documents: string[] }

export default function LoanApproval() {
  const loans = useApi<Loan[]>("/staff/loans");
  const [selected, setSelected] = React.useState<Loan | null>(null);
  const detail = useApi<Detail>(selected ? `/staff/loans/${selected.id}` : "", !!selected);
  const action = useAction("Updated");
  const documents = useApi<DocumentMeta[]>(selected ? `/staff/customers/${selected.customer_id}/documents` : "", !!selected);
  return (
    <>
      <PageHeader title="Loan approval" description="Approval disburses the funds immediately" />
      <DataTable rows={loans.data} loading={loans.isLoading} error={loans.isError} empty="No applications waiting" columns={[
        { header: "Type", cell: (l) => label(l.loan_type) },
        { header: "Amount", cell: (l) => money(l.principal) },
        { header: "Tenure", cell: (l) => `${l.tenure_months} months` },
        { header: "Status", cell: (l) => <Badge value={l.status} /> },
        { header: "", cell: (l) => l.status === "submitted"
          ? <Button size="sm" onClick={() => action.mutate({ url: `/staff/loans/${l.id}/review` })}>Start review</Button>
          : <Button size="sm" variant="outline" onClick={() => setSelected(l)}>Decide</Button> },
      ]} />
      <Modal title="Loan decision" open={!!selected} onOpenChange={(o) => !o && setSelected(null)}>
        {selected && detail.data && <>
          <p className="text-sm"><b>{detail.data.customer.full_name}</b> · income {money(detail.data.monthly_income)} · EMI {money(selected.emi)}</p>
          <p className="my-2 text-sm text-muted-foreground">{selected.purpose}</p>
          <p className="mb-3 text-sm">{detail.data.missing_documents.length
            ? `Missing documents: ${detail.data.missing_documents.map(label).join(", ")}` : "All required documents are uploaded. Review them before approving."}</p>
          <ul className="mb-4">
            {documents.data?.map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-2 border-b py-2 text-sm">
                <span>{label(d.kind)} · {d.filename}</span>
                <Button size="sm" variant="outline" onClick={() => download(`/staff/documents/${d.id}`, d.filename).catch((e) => toast.error(errorMessage(e)))}>Download</Button>
              </li>
            ))}
          </ul>
          <ApiForm submit="Record decision" pending={action.isPending}
            fields={[{ name: "approve", label: "Decision", type: "select", options: [{ value: "false", label: "Reject" }, { value: "true", label: "Approve and disburse" }] },
              { name: "note", label: "Note to customer", type: "textarea", required: false }]}
            onSubmit={(v) => action.mutate({ url: `/staff/loans/${selected.id}/decision`, body: { approve: v.approve === "true", note: v.note } },
              { onSuccess: () => setSelected(null) })} />
        </>}
      </Modal>
    </>
  );
}
