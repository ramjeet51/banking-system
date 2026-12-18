"use client";
import { useParams } from "next/navigation";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { transactionColumns } from "@/components/transaction-columns";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Account, Page, Transaction } from "@/types";
import { label, money } from "@/utils/format";
import { randomId } from "@/utils/uuid";

export default function AccountDetail() {
  const { id } = useParams<{ id: string }>();
  const account = useApi<Account>(`/accounts/${id}`);
  const history = useApi<Page<Transaction>>(`/transactions?account_id=${id}&size=50`);
  const action = useAction("Done");
  const [modal, setModal] = React.useState<{ kind: "deposit" | "withdraw"; key: string } | null>(null);
  const a = account.data;
  if (account.isError) return <Card>Account not found.</Card>;
  if (!a) return <Skeleton className="h-60" />;
  const fixed = a.account_type === "fixed_deposit";
  const open = (kind: "deposit" | "withdraw") => setModal({ kind, key: randomId() });
  return (
    <>
      <PageHeader title={`${label(a.account_type)} account`} description={a.account_number} actions={a.status !== "closed" && <>
        {!fixed && <><Button onClick={() => open("deposit")}>Deposit</Button>
          <Button variant="outline" onClick={() => open("withdraw")}>Withdraw</Button></>}
        {a.status === "active" && <Button variant="destructive" onClick={() => {
          if (window.confirm(fixed ? "Close this deposit? Closing early pays no interest." : "Close this account?"))
            action.mutate({ url: `/accounts/${a.id}/close` });
        }}>Close account</Button>}</>} />
      <Modal title={modal?.kind === "deposit" ? "Deposit money" : "Withdraw money"} open={!!modal} onOpenChange={(o) => !o && setModal(null)}>
        <ApiForm submit="Confirm" pending={action.isPending} fields={[{ name: "amount", label: "Amount", type: "number" }]}
          onSubmit={(v) => modal && action.mutate(
            { url: `/transactions/${modal.kind}`, body: { account_id: a.id, amount: v.amount }, key: modal.key },
            { onSuccess: () => setModal(null) })} />
      </Modal>
      <Card className="mb-6 grid gap-4 sm:grid-cols-3">
        <div><p className="text-sm text-muted-foreground">Balance</p><p className="text-2xl font-extrabold">{money(a.balance)}</p></div>
        <div><p className="text-sm text-muted-foreground">Available</p><p className="text-2xl font-extrabold">{money(a.available_balance)}</p></div>
        <div><p className="text-sm text-muted-foreground">Status</p><Badge value={a.status} />
          {fixed && <p className="mt-1 text-sm">{a.interest_rate}% · matures {a.maturity_date}</p>}</div>
      </Card>
      <DataTable rows={history.data?.items} loading={history.isLoading} error={history.isError}
        columns={transactionColumns} search={(t) => `${t.description} ${t.reference}`} />
    </>
  );
}
