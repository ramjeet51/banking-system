"use client";
import { Search } from "lucide-react";
import * as React from "react";
import { inputClass } from "@/components/form";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export interface Column<T> { header: string; cell: (row: T) => React.ReactNode }

export function DataTable<T extends { id: number | string }>({ rows, columns, loading, error,
  empty = "Nothing here yet", search, toolbar }: {
  rows?: T[]; columns: Column<T>[]; loading?: boolean; error?: boolean; empty?: string;
  search?: (row: T) => string; toolbar?: React.ReactNode;
}) {
  const [query, setQuery] = React.useState("");
  const visible = search && query
    ? rows?.filter((r) => search(r).toLowerCase().includes(query.toLowerCase())) : rows;
  return (
    <Card className="p-0">
      {(search || toolbar) && (
        <div className="flex flex-wrap items-center gap-2 border-b p-3">
          {search && (
            <div className="relative min-w-48 flex-1">
              <Search size={15} className="absolute left-3 top-3.5 text-muted-foreground" />
              <input aria-label="Search" placeholder="Search" value={query}
                onChange={(e) => setQuery(e.target.value)} className={`${inputClass} pl-9`} />
            </div>
          )}
          {toolbar}
        </div>
      )}
      {loading ? (
        <div className="space-y-2 p-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-10" />)}</div>
      ) : error ? (
        <p className="p-10 text-center text-sm text-destructive">Could not load this data. Refresh to try again.</p>
      ) : !visible?.length ? (
        <p className="p-10 text-center text-sm text-muted-foreground">{empty}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-muted-foreground">
              <tr>{columns.map((c) => <th key={c.header} className="px-4 py-3 font-semibold">{c.header}</th>)}</tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={row.id} className="border-t hover:bg-muted/50">
                  {columns.map((c) => <td key={c.header} className="px-4 py-3 align-middle">{c.cell(row)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
