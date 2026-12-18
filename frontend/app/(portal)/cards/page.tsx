"use client";
import { motion } from "framer-motion";
import * as React from "react";
import { spendable } from "@/components/account-options";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { transactionColumns } from "@/components/transaction-columns";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Account, Card, Transaction } from "@/types";
import { label, money } from "@/utils/format";

export default function Cards() {
  const cards = useApi<Card[]>("/cards");
  const accounts = useApi<Account[]>("/accounts");
  const action = useAction("Done");
  const [modal, setModal] = React.useState<{ kind: "new" } | { kind: "pay" | "buy" | "history"; card: Card } | null>(null);
  const history = useApi<Transaction[]>(modal?.kind === "history" ? `/cards/${modal.card.id}/transactions` : "", modal?.kind === "history");
  const close = { onSuccess: () => setModal(null) };
  const dismiss = (o: boolean) => !o && setModal(null);
  return (
    <>
      <PageHeader title="Cards" actions={<Button onClick={() => setModal({ kind: "new" })}>Request a card</Button>} />
      <Modal title="Request a card" open={modal?.kind === "new"} onOpenChange={dismiss}>
        <ApiForm submit="Request" pending={action.isPending}
          fields={[{ name: "card_type", label: "Card type", type: "select", options: [{ value: "debit", label: "Debit" }, { value: "credit", label: "Credit" }] },
            { name: "account_id", label: "Linked account", type: "select", options: spendable(accounts.data) }]}
          onSubmit={(body) => action.mutate({ url: "/cards", body }, close)} />
      </Modal>
      <Modal title="Pay credit card bill" open={modal?.kind === "pay"} onOpenChange={dismiss}>
        <ApiForm submit="Pay" pending={action.isPending}
          fields={[{ name: "account_id", label: "Pay from", type: "select", options: spendable(accounts.data) }, { name: "amount", label: "Amount", type: "number" }]}
          onSubmit={(body) => modal?.kind === "pay" && action.mutate({ url: `/cards/${modal.card.id}/pay`, body }, close)} />
      </Modal>
      <Modal title="Test purchase (demo)" open={modal?.kind === "buy"} onOpenChange={dismiss}>
        <ApiForm submit="Purchase" pending={action.isPending}
          fields={[{ name: "merchant", label: "Merchant" }, { name: "amount", label: "Amount", type: "number" }]}
          onSubmit={(body) => modal?.kind === "buy" && action.mutate({ url: `/cards/${modal.card.id}/purchase`, body }, close)} />
      </Modal>
      <Modal title="Card transactions" open={modal?.kind === "history"} onOpenChange={dismiss}>
        <DataTable rows={history.data} loading={history.isLoading} columns={transactionColumns} />
      </Modal>
      {cards.isLoading && <Skeleton className="h-48" />}
      {cards.data?.length === 0 && <p className="text-muted-foreground">No cards yet.</p>}
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {cards.data?.map((c) => (
          <motion.div key={c.id} initial={{ opacity: 0, rotateX: -12 }} animate={{ opacity: 1, rotateX: 0 }}>
            <div className={`rounded-2xl p-5 text-white shadow-lg ${c.card_type === "credit" ? "bg-gradient-to-br from-slate-900 to-indigo-700" : "bg-gradient-to-br from-emerald-800 to-sky-700"} ${c.status !== "active" ? "grayscale" : ""}`}>
              <div className="flex justify-between text-sm font-bold"><span>{process.env.NEXT_PUBLIC_BANK_NAME}</span><span>{label(c.card_type)}</span></div>
              <p className="my-7 font-mono text-xl tracking-widest">•••• •••• •••• {c.last4}</p>
              <div className="flex justify-between text-xs"><span>Valid thru {c.expiry.slice(5, 7)}/{c.expiry.slice(2, 4)}</span>
                {c.card_type === "credit" && <span>Used {money(c.outstanding)} of {money(c.credit_limit)}</span>}</div>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <Badge value={c.status} />
              {c.status === "active" && <>
                <Button size="sm" variant="destructive" onClick={() => action.mutate({ url: `/cards/${c.id}/block`, body: { reason: "Blocked by customer" } })}>Block</Button>
                <Button size="sm" variant="outline" onClick={() => setModal({ kind: "buy", card: c })}>Test purchase</Button></>}
              {c.status === "blocked" && <Button size="sm" variant="outline" onClick={() => action.mutate({ url: `/cards/${c.id}/unblock` })}>Unblock</Button>}
              {c.card_type === "credit" && Number(c.outstanding) > 0 && <Button size="sm" onClick={() => setModal({ kind: "pay", card: c })}>Pay bill</Button>}
              <Button size="sm" variant="ghost" onClick={() => setModal({ kind: "history", card: c })}>History</Button>
            </div>
          </motion.div>
        ))}
      </div>
    </>
  );
}
