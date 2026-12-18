"use client";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Card, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import type { Ticket } from "@/types";

export default function Support() {
  const { data } = useApi<Ticket[]>("/tickets");
  const send = useAction("Ticket opened");
  return (
    <>
      <PageHeader title="Support" />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card><CardTitle>New request</CardTitle>
          <ApiForm submit="Send" pending={send.isPending}
            fields={[{ name: "subject", label: "Subject" }, { name: "message", label: "How can we help?", type: "textarea" }]}
            onSubmit={(body, _, form) => send.mutate({ url: "/tickets", body }, { onSuccess: () => form.reset() })} />
        </Card>
        <div className="space-y-3">
          {data?.map((t) => (
            <Card key={t.id}>
              <div className="flex justify-between gap-2"><b>{t.subject}</b><Badge value={t.status} /></div>
              <p className="text-sm text-muted-foreground">{t.message}</p>
              {t.reply && <p className="mt-2 rounded-xl bg-muted p-3 text-sm">{t.reply}</p>}
            </Card>
          ))}
        </div>
      </div>
    </>
  );
}
