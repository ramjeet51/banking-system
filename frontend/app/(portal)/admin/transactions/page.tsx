"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { Pager } from "@/components/pager";
import { transactionColumns } from "@/components/transaction-columns";
import { PageHeader } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";
import type { Page, Transaction } from "@/types";

export default function Monitor() {
  const [page, setPage] = React.useState(1);
  const { data, isLoading, isError } = useApi<Page<Transaction>>(`/admin/transactions?page=${page}`);
  return (
    <>
      <PageHeader title="Transaction monitoring" />
      <DataTable rows={data?.items} loading={isLoading} error={isError} columns={transactionColumns} />
      <Pager page={page} size={25} total={data?.total} onChange={setPage} />
    </>
  );
}
