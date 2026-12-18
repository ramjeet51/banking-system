"use client";
import * as React from "react";
import { DataTable } from "@/components/data-table";
import { ApiForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import { useAuth } from "@/store/auth";
import type { DocumentMeta, Session, User } from "@/types";
import { dateTime, label } from "@/utils/format";

export default function Settings() {
  const setUser = useAuth((s) => s.setUser);
  const me = useApi<User>("/me");
  const user = me.data;
  React.useEffect(() => { if (user) setUser(user); }, [user, setUser]);
  const sessions = useApi<Session[]>("/auth/sessions");
  const documents = useApi<DocumentMeta[]>("/documents", user?.role === "customer");
  const action = useAction("Saved");
  const [secret, setSecret] = React.useState<{ secret: string; uri: string } | null>(null);
  if (!user) return null;
  const customer = user.role === "customer";
  return (
    <>
      <PageHeader title="Settings" description={user.email} />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card><CardTitle>Profile</CardTitle>
          <ApiForm submit="Save profile" pending={action.isPending}
            fields={[{ name: "full_name", label: "Full name", defaultValue: user.full_name },
              { name: "phone", label: "Phone", defaultValue: user.phone },
              ...(customer ? [{ name: "address", label: "Address", defaultValue: user.address ?? "", required: false }] : [])]}
            onSubmit={(body) => action.mutate({ method: "put", url: "/me", body })} />
        </Card>
        {customer && (
          <Card><CardTitle>Identity verification (KYC) <Badge value={user.kyc_status ?? "not_submitted"} /></CardTitle>
            {user.kyc_note && <p className="mb-3 text-sm text-muted-foreground">{user.kyc_note}</p>}
            {user.kyc_status !== "verified" && <>
              <p className="mb-2 text-sm font-semibold">1. Upload identity document</p>
              <ApiForm submit="Upload"
                fields={[{ name: "kind", label: "Type", type: "select", options: ["identity", "address_proof"].map((v) => ({ value: v, label: label(v) })) },
                  { name: "file", label: "File (PDF, PNG, JPEG)", type: "file" }]}
                onSubmit={(_, data, form) => action.mutate({ url: "/documents", body: data }, { onSuccess: () => form.reset() })} />
              <p className="my-2 text-xs text-muted-foreground">Uploaded: {documents.data?.map((d) => label(d.kind)).join(", ") || "nothing yet"}</p>
              <p className="mb-2 mt-4 text-sm font-semibold">2. Submit details</p>
              <ApiForm submit="Submit for verification"
                fields={[{ name: "dob", label: "Date of birth", type: "date" }, { name: "address", label: "Address", defaultValue: user.address ?? "" },
                  { name: "national_id", label: "National ID number" }]}
                onSubmit={(body) => action.mutate({ url: "/kyc", body })} />
            </>}
          </Card>
        )}
        <Card><CardTitle>Change password</CardTitle>
          <ApiForm submit="Update password"
            fields={[{ name: "current_password", label: "Current password", type: "password" }, { name: "new_password", label: "New password", type: "password" }]}
            onSubmit={(body, _, form) => action.mutate({ url: "/auth/change-password", body }, { onSuccess: () => form.reset() })} />
        </Card>
        <Card><CardTitle>Two-factor authentication <Badge value={user.totp_enabled ? "active" : "disabled"} /></CardTitle>
          {!user.totp_enabled && !secret && <Button onClick={() => action.mutate({ url: "/auth/2fa/setup" }, { onSuccess: setSecret })}>Start setup</Button>}
          {secret && !user.totp_enabled && <p className="mb-3 break-all text-sm">Add this key to your authenticator app: <code className="font-bold">{secret.secret}</code>{" "}
            <a href={secret.uri} className="text-primary">Open in app</a></p>}
          {(secret || user.totp_enabled) && (
            <ApiForm key={String(user.totp_enabled)} submit={user.totp_enabled ? "Turn off" : "Turn on"}
              fields={[{ name: "code", label: "Current code", autoComplete: "one-time-code" }]}
              onSubmit={(body, _, form) => action.mutate({ url: `/auth/2fa/${user.totp_enabled ? "disable" : "enable"}`, body },
                { onSuccess: () => { setSecret(null); form.reset(); } })} />
          )}
        </Card>
      </div>
      <h2 className="mb-3 mt-8 font-bold">Signed-in devices</h2>
      <DataTable rows={sessions.data} loading={sessions.isLoading} columns={[
        { header: "Device", cell: (s) => <span className="line-clamp-2 max-w-md text-xs">{s.user_agent}</span> },
        { header: "IP", cell: (s) => s.ip_address },
        { header: "Since", cell: (s) => dateTime(s.created_at) },
        { header: "", cell: (s) => s.current ? <Badge value="active" /> : <Button size="sm" variant="destructive"
          onClick={() => action.mutate({ method: "delete", url: `/auth/sessions/${s.id}` })}>Sign out</Button> },
      ]} />
    </>
  );
}
