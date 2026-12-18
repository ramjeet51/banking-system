"use client";
import { motion } from "framer-motion";
import Link from "next/link";
import * as React from "react";
import { spendable } from "@/components/account-options";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Account } from "@/types";
import { label, money } from "@/utils/format";

export default function Accounts() {
  const { data } = useApi<Account[]>("/accounts");
  const [modal, setModal] = React.useState<"new" | "fd" | null>(null);
  const action = useAction("Request submitted");
  const done = { onSuccess: () => setModal(null) };
  return (
    <>
      <PageHeader title="My accounts" actions={<>
        <Button onClick={() => setModal("new")}>Open account</Button>
        <Button variant="outline" onClick={() => setModal("fd")}>New fixed deposit</Button></>} />
      <Modal title="Open an account" open={modal === "new"} onOpenChange={(o) => !o && setModal(null)}>
        <ApiForm submit="Apply" pending={action.isPending}
          fields={[{ name: "account_type", label: "Account type", type: "select",
            options: [{ value: "savings", label: "Savings" }, { value: "current", label: "Current" }] }]}
          onSubmit={(body) => action.mutate({ url: "/accounts", body }, done)} />
      </Modal>
      <Modal title="New fixed deposit" open={modal === "fd"} onOpenChange={(o) => !o && setModal(null)}>
        <ApiForm submit="Open deposit" pending={action.isPending}
          fields={[{ name: "source_account_id", label: "Fund from", type: "select", options: spendable(data) },
            { name: "amount", label: "Amount", type: "number" },
            { name: "term_months", label: "Term in months (3 to 120)", type: "number", defaultValue: 12 }]}
          onSubmit={(v) => action.mutate({ url: "/accounts/fixed-deposit",
            body: { ...v, term_months: Math.round(Number(v.term_months)) } }, done)} />
      </Modal>
      {!data && <Skeleton className="h-40" />}
      {data?.length === 0 && <Card>No accounts yet. Complete KYC, then apply for one.</Card>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((a, i) => (
          <motion.div key={a.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.04 }} whileHover={{ y: -3 }}>
            <Link href={`/accounts/${a.id}`}>
              <Card className="bg-gradient-to-br from-primary/10 to-accent/10">
                <div className="flex justify-between"><span className="font-bold">{label(a.account_type)}</span><Badge value={a.status} /></div>
                <p className="mt-1 font-mono text-sm text-muted-foreground">{a.account_number}</p>
                <p className="mt-6 text-2xl font-extrabold tabular-nums">{money(a.balance)}</p>
              </Card>
            </Link>
          </motion.div>
        ))}
      </div>
    </>
  );
}
