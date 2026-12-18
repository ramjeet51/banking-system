"use client";
import { useRouter } from "next/navigation";
import * as React from "react";
import { ApiForm } from "@/components/form";
import { Card } from "@/components/ui/card";
import { useAction } from "@/hooks/use-api";

export default function ForgotPassword() {
  const router = useRouter();
  const [email, setEmail] = React.useState<string | null>(null);
  const request = useAction("If that email is registered, a code has been sent");
  const reset = useAction("Password updated. Please sign in.");
  return (
    <Card className="mx-auto max-w-sm">
      <h1 className="mb-4 text-2xl font-extrabold">Reset password</h1>
      {email ? (
        <ApiForm key="reset" submit="Set new password" pending={reset.isPending}
          fields={[{ name: "code", label: "Code from email", autoComplete: "one-time-code" },
            { name: "new_password", label: "New password", type: "password", autoComplete: "new-password" }]}
          onSubmit={(v) => reset.mutate({ url: "/auth/reset-password", body: { email, ...v } },
            { onSuccess: () => router.push("/login") })} />
      ) : (
        <ApiForm key="request" submit="Send code" pending={request.isPending}
          fields={[{ name: "email", label: "Email", type: "email" }]}
          onSubmit={(body) => request.mutate({ url: "/auth/forgot-password", body }, { onSuccess: () => setEmail(body.email) })} />
      )}
    </Card>
  );
}
