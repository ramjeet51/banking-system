"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { inputClass } from "@/components/form";
import { transactionColumns } from "@/components/transaction-columns";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";
import type { Page, Transaction } from "@/types";
import { label } from "@/utils/format";

const TYPES = ["deposit", "withdrawal", "internal_transfer", "external_transfer", "fee", "reversal",
  "interest", "loan_disbursement", "loan_repayment", "card_purchase", "card_payment"];

export default function Transactions() {
  const [page, setPage] = React.useState(1);
  const [type, setType] = React.useState("");
  const [search, setSearch] = React.useState("");
  const query = new URLSearchParams({ page: String(page), size: "20", ...(type && { type }), ...(search && { search }) });
  const { data, isLoading, isError } = useApi<Page<Transaction>>(`/transactions?${query}`);
  const pages = Math.max(1, Math.ceil((data?.total ?? 0) / 20));
  return (
    <>
      <PageHeader title="Transactions" />
      <DataTable rows={data?.items} loading={isLoading} error={isError} columns={transactionColumns} toolbar={<>
        <input aria-label="Search transactions" placeholder="Search description or reference" value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1); }} className={`${inputClass} flex-1`} />
        <select aria-label="Type" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }} className={`${inputClass} !w-auto`}>
          <option value="">All types</option>{TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
        </select></>} />
      <div className="mt-4 flex items-center justify-end gap-3 text-sm">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
        Page {page} of {pages}
        <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
      </div>
    </>
  );
}
