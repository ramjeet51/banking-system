"use client";
import * as React from "react";
import { toast } from "sonner";
import { ApiForm } from "@/components/form";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/widgets";
import { useApi } from "@/hooks/use-api";
import { download, errorMessage } from "@/services/api";
import type { Account } from "@/types";
import { label, maskAccount } from "@/utils/format";

export default function Statements() {
  const { data } = useApi<Account[]>("/accounts");
  const [busy, setBusy] = React.useState(false);
  const month = new Date().toISOString().slice(0, 7);
  return (
    <>
      <PageHeader title="Statements" description="Monthly or custom range, as PDF or CSV" />
      <Card className="max-w-md">
        <ApiForm submit="Download" pending={busy}
          fields={[{ name: "account", label: "Account", type: "select", options: data?.map((a) => ({ value: a.id, label: `${label(a.account_type)} ${maskAccount(a.account_number)}` })) },
            { name: "start", label: "From", type: "date", defaultValue: `${month}-01` },
            { name: "end", label: "To", type: "date", defaultValue: new Date().toISOString().slice(0, 10) },
            { name: "format", label: "Format", type: "select", options: [{ value: "pdf", label: "PDF" }, { value: "csv", label: "CSV" }] }]}
          onSubmit={async (v) => {
            setBusy(true);
            try { await download(`/statements/${v.account}?start=${v.start}&end=${v.end}&format=${v.format}`, `statement-${v.start}-${v.end}.${v.format}`); }
            catch (e) { toast.error(errorMessage(e)); }
            finally { setBusy(false); }
          }} />
      </Card>
    </>
  );
}
