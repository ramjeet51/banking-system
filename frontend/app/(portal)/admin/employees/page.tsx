"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Page, User } from "@/types";

export default function Employees() {
  const { data, isLoading, isError } = useApi<Page<User>>("/admin/users?role=employee&size=100");
  const [open, setOpen] = React.useState(false);
  const action = useAction("Saved");
  return (
    <>
      <PageHeader title="Employee management" actions={<Button onClick={() => setOpen(true)}>Add employee</Button>} />
      <Modal title="Add employee" open={open} onOpenChange={setOpen}>
        <ApiForm submit="Create" pending={action.isPending}
          fields={[{ name: "full_name", label: "Full name" }, { name: "email", label: "Email", type: "email" },
            { name: "phone", label: "Phone" }, { name: "password", label: "Temporary password", type: "password", autoComplete: "new-password" }]}
          onSubmit={(body) => action.mutate({ url: "/admin/employees", body }, { onSuccess: () => setOpen(false) })} />
      </Modal>
      <DataTable rows={data?.items} loading={isLoading} error={isError} search={(u) => `${u.full_name} ${u.email}`} columns={[
        { header: "Name", cell: (u) => u.full_name },
        { header: "Email", cell: (u) => u.email },
        { header: "Phone", cell: (u) => u.phone },
        { header: "Login", cell: (u) => <Badge value={u.is_active ? "active" : "disabled"} /> },
        { header: "", cell: (u) => <Button size="sm" variant="outline"
          onClick={() => action.mutate({ url: `/admin/users/${u.id}/active`, body: { active: !u.is_active } })}>{u.is_active ? "Disable" : "Enable"}</Button> },
      ]} />
    </>
  );
}
