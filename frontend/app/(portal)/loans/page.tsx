"use client";
import * as React from "react";
import { toast } from "sonner";
import { spendable } from "@/components/account-options";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/services/api";
import type { Account, Loan } from "@/types";
import { label, money } from "@/utils/format";

const TYPES = ["personal", "home", "vehicle", "education"].map((v) => ({ value: v, label: `${label(v)} loan` }));
const DOCS = ["identity", "income_proof", "property_papers", "vehicle_quotation", "admission_letter"].map((v) => ({ value: v, label: label(v) }));
interface Quote { emi: string; annual_rate: string; total_interest: string }

export default function Loans() {
  const loans = useApi<Loan[]>("/loans");
  const accounts = useApi<Account[]>("/accounts");
  const action = useAction("Done");
  const [quote, setQuote] = React.useState<Quote | null>(null);
  const [modal, setModal] = React.useState<{ kind: "apply" } | { kind: "pay" | "upload" | "plan"; loan: Loan } | null>(null);
  const plan = useApi<{ installment: number; principal: string; interest: string; balance: string }[]>(
    modal?.kind === "plan" ? `/loans/${modal.loan.id}/schedule` : "", modal?.kind === "plan");
  const close = { onSuccess: () => setModal(null) };
  return (
    <>
      <PageHeader title="Loans" actions={<Button onClick={() => setModal({ kind: "apply" })}>Apply for a loan</Button>} />
      <Card className="mb-6 max-w-xl">
        <CardTitle>EMI calculator</CardTitle>
        <ApiForm submit="Calculate" fields={[{ name: "loan_type", label: "Loan", type: "select", options: TYPES },
          { name: "principal", label: "Amount", type: "number" }, { name: "tenure_months", label: "Months", type: "number", defaultValue: 24 }]}
          onSubmit={(v) => api.post<Quote>("/public/emi", { ...v, tenure_months: Math.round(Number(v.tenure_months)) })
            .then((r) => setQuote(r.data)).catch((e) => toast.error(errorMessage(e)))} />
        {quote && <p className="mt-3 text-sm">EMI <b className="text-lg">{money(quote.emi)}</b> at {quote.annual_rate}% · total interest {money(quote.total_interest)}</p>}
      </Card>
      <Modal title="Apply for a loan" open={modal?.kind === "apply"} onOpenChange={(o) => !o && setModal(null)}>
        <ApiForm submit="Submit application" pending={action.isPending}
          fields={[{ name: "loan_type", label: "Loan type", type: "select", options: TYPES },
            { name: "principal", label: "Amount", type: "number" },
            { name: "tenure_months", label: "Tenure in months", type: "number" },
            { name: "account_id", label: "Disburse to", type: "select", options: spendable(accounts.data) },
            { name: "monthly_income", label: "Monthly income", type: "number" },
            { name: "purpose", label: "Purpose", type: "textarea" }]}
          onSubmit={(v) => action.mutate({ url: "/loans", body: { ...v, tenure_months: Math.round(Number(v.tenure_months)) } }, close)} />
      </Modal>
      <Modal title="Pay instalment" open={modal?.kind === "pay"} onOpenChange={(o) => !o && setModal(null)}>
        <ApiForm submit="Pay EMI" pending={action.isPending}
          fields={[{ name: "account_id", label: "Pay from", type: "select", options: spendable(accounts.data) }]}
          onSubmit={(body) => modal?.kind === "pay" && action.mutate({ url: `/loans/${modal.loan.id}/pay`, body }, close)} />
      </Modal>
      <Modal title="Upload document" open={modal?.kind === "upload"} onOpenChange={(o) => !o && setModal(null)}>
        <ApiForm submit="Upload" pending={action.isPending}
          fields={[{ name: "kind", label: "Document type", type: "select", options: DOCS }, { name: "file", label: "File (PDF, PNG, JPEG)", type: "file" }]}
          onSubmit={(_, data) => { if (modal?.kind !== "upload") return; data.set("loan_id", String(modal.loan.id)); action.mutate({ url: "/documents", body: data }, close); }} />
      </Modal>
      <Modal title="Repayment schedule" open={modal?.kind === "plan"} onOpenChange={(o) => !o && setModal(null)}>
        <table className="w-full text-right text-sm">
          <thead><tr><th>#</th><th>Principal</th><th>Interest</th><th>Balance</th></tr></thead>
          <tbody>{plan.data?.map((r) => <tr key={r.installment} className="border-t"><td>{r.installment}</td><td>{money(r.principal)}</td><td>{money(r.interest)}</td><td>{money(r.balance)}</td></tr>)}</tbody>
        </table>
      </Modal>
      <DataTable rows={loans.data} loading={loans.isLoading} error={loans.isError} empty="No loan applications" columns={[
        { header: "Loan", cell: (l) => <><b>{label(l.loan_type)}</b><p className="text-xs text-muted-foreground">{l.annual_rate}% · {l.tenure_months} months</p></> },
        { header: "Amount", cell: (l) => money(l.principal) },
        { header: "EMI", cell: (l) => money(l.emi) },
        { header: "Progress", cell: (l) => l.status === "active" ? `${money(l.outstanding)} left (${l.paid_installments} paid)` : "—" },
        { header: "Status", cell: (l) => <><Badge value={l.status} />{l.review_note && <p className="text-xs text-muted-foreground">{l.review_note}</p>}</> },
        { header: "", cell: (l) => <div className="flex gap-2">
          <Button size="sm" variant="ghost" onClick={() => setModal({ kind: "plan", loan: l })}>Schedule</Button>
          {["submitted", "under_review"].includes(l.status) && <Button size="sm" variant="outline" onClick={() => setModal({ kind: "upload", loan: l })}>Add document</Button>}
          {l.status === "active" && <Button size="sm" onClick={() => setModal({ kind: "pay", loan: l })}>Pay EMI</Button>}
        </div> },
      ]} />
    </>
  );
}
