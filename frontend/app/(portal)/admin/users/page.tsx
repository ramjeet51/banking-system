"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { inputClass } from "@/components/form";
import { Pager } from "@/components/pager";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Page, User } from "@/types";
import { label } from "@/utils/format";

export default function UserManagement() {
  const [page, setPage] = React.useState(1);
  const [role, setRole] = React.useState("");
  const [search, setSearch] = React.useState("");
  const query = new URLSearchParams({ page: String(page), size: "20", ...(role && { role }), ...(search && { search }) });
  const { data, isLoading, isError } = useApi<Page<User>>(`/admin/users?${query}`);
  const action = useAction("Updated");
  return (
    <>
      <PageHeader title="User management" />
      <DataTable rows={data?.items} loading={isLoading} error={isError} toolbar={<>
        <input aria-label="Search users" placeholder="Search name or email" value={search} className={`${inputClass} flex-1`}
          onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select aria-label="Role" value={role} className={`${inputClass} !w-auto`} onChange={(e) => { setRole(e.target.value); setPage(1); }}>
          <option value="">All roles</option>{["customer", "employee", "admin"].map((r) => <option key={r} value={r}>{label(r)}</option>)}
        </select></>}
        columns={[
          { header: "Name", cell: (u) => <><b>{u.full_name}</b><p className="text-xs text-muted-foreground">{u.email}</p></> },
          { header: "Role", cell: (u) => label(u.role) },
          { header: "KYC", cell: (u) => u.kyc_status ? <Badge value={u.kyc_status} /> : "—" },
          { header: "Login", cell: (u) => <Badge value={u.is_active ? "active" : "disabled"} /> },
          { header: "", cell: (u) => u.role !== "admin" && <Button size="sm" variant={u.is_active ? "destructive" : "outline"}
            onClick={() => action.mutate({ url: `/admin/users/${u.id}/active`, body: { active: !u.is_active } })}>
            {u.is_active ? "Disable" : "Enable"}</Button> },
        ]} />
      <Pager page={page} size={20} total={data?.total} onChange={setPage} />
    </>
  );
}
