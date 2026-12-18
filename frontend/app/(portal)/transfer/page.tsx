"use client";
import * as React from "react";
import { spendable } from "@/components/account-options";
import { DataTable } from "@/components/data-table";
import { ApiForm, type Field } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Account, Beneficiary, Schedule } from "@/types";
import { dateTime, label, maskAccount, money } from "@/utils/format";
import { randomId } from "@/utils/uuid";

type Mode = "beneficiary" | "own" | "schedule";

export default function Transfer() {
  const accounts = useApi<Account[]>("/accounts");
  const payees = useApi<Beneficiary[]>("/beneficiaries");
  const schedules = useApi<Schedule[]>("/scheduled-transfers");
  const [mode, setMode] = React.useState<Mode>("beneficiary");
  const [attempt, setAttempt] = React.useState(0);
  // A new key per form fill: retrying the same submission cannot pay twice.
  const [key, setKey] = React.useState(randomId);
  React.useEffect(() => setKey(randomId()), [attempt, mode]);
  const send = useAction("Transfer submitted");
  const cancel = useAction("Schedule cancelled");

  const from = spendable(accounts.data);
  const verified = (payees.data ?? []).filter((b) => b.status === "verified")
    .map((b) => ({ value: b.id, label: `${b.nickname} · ${b.bank_name} ${maskAccount(b.account_number)}` }));
  const fields: Field[] = [
    { name: "source_account_id", label: "From", type: "select", options: from },
    mode === "own"
      ? { name: "destination_account_id", label: "To my account", type: "select", options: from }
      : { name: "beneficiary_id", label: "Beneficiary", type: "select", options: verified, hint: verified.length ? undefined : "You have no verified beneficiaries yet." },
    { name: "amount", label: "Amount", type: "number" },
    { name: "description", label: "Note", required: false },
    ...(mode === "schedule" ? [
      { name: "frequency", label: "Repeat", type: "select" as const, options: ["once", "daily", "weekly", "monthly"].map((v) => ({ value: v, label: label(v) })) },
      { name: "start_at", label: "First payment", type: "datetime-local" as const },
      { name: "runs", label: "Number of payments (ignored for once)", type: "number" as const, defaultValue: 1 },
    ] : []),
  ];

  return (
    <>
      <PageHeader title="Transfer money" />
      <Card className="max-w-xl">
        <div className="mb-4 flex flex-wrap gap-2">
          {([["beneficiary", "To beneficiary"], ["own", "Between my accounts"], ["schedule", "Schedule"]] as const).map(([m, text]) => (
            <Button key={m} size="sm" variant={mode === m ? "default" : "outline"} onClick={() => setMode(m)}>{text}</Button>
          ))}
        </div>
        <ApiForm key={`${mode}-${attempt}`} fields={fields} pending={send.isPending}
          submit={mode === "schedule" ? "Schedule transfer" : "Send money"}
          onSubmit={(v) => {
            const to = mode === "own" ? "your own account" : "this beneficiary";
            if (!window.confirm(`Send ${money(v.amount)} to ${to}?`)) return;
            const call = mode === "schedule"
              ? { url: "/scheduled-transfers", body: { ...v, runs: Math.round(Number(v.runs)), start_at: new Date(v.start_at).toISOString() } }
              : { url: "/transactions/transfer", body: v, key };
            send.mutate(call, { onSuccess: () => setAttempt((n) => n + 1) });
          }} />
      </Card>
      <CardTitle className="mt-8">Scheduled transfers</CardTitle>
      <DataTable rows={schedules.data} loading={schedules.isLoading} empty="No scheduled transfers" columns={[
        { header: "Next run", cell: (s) => dateTime(s.next_run_at) },
        { header: "Payee", cell: (s) => payees.data?.find((b) => b.id === s.beneficiary_id)?.nickname ?? "—" },
        { header: "Amount", cell: (s) => money(s.amount) },
        { header: "Repeat", cell: (s) => `${label(s.frequency)} (${s.remaining_runs} left)` },
        { header: "Status", cell: (s) => <><Badge value={s.status} />{s.last_error && <p className="text-xs text-destructive">{s.last_error}</p>}</> },
        { header: "", cell: (s) => s.status === "active" && <Button size="sm" variant="destructive"
          onClick={() => cancel.mutate({ method: "delete", url: `/scheduled-transfers/${s.id}` })}>Cancel</Button> },
      ]} />
    </>
  );
}
