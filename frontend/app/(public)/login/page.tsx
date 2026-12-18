"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";
import { homeFor } from "@/components/app-shell";
import { ApiForm } from "@/components/form";
import { Card } from "@/components/ui/card";
import { api, errorMessage } from "@/services/api";
import { useAuth } from "@/store/auth";
import type { TokenResponse } from "@/types";

export default function Login() {
  const router = useRouter();
  const setSession = useAuth((s) => s.setSession);
  const [mfa, setMfa] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState(false);

  async function submit(url: string, body: object) {
    setPending(true);
    try {
      const { data } = await api.post<TokenResponse>(url, body);
      if (data.mfa_required) return setMfa(data.mfa_token);
      setSession(data.access_token!, data.user!);
      router.push(homeFor(data.user!.role));
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setPending(false);
    }
  }

  return (
    <Card className="mx-auto max-w-sm">
      <h1 className="mb-4 text-2xl font-extrabold">{mfa ? "Two-factor code" : "Sign in"}</h1>
      {mfa ? (
        <ApiForm key="mfa" submit="Verify" pending={pending}
          fields={[{ name: "code", label: "Code from your authenticator app", autoComplete: "one-time-code" }]}
          onSubmit={(v) => submit("/auth/login/2fa", { mfa_token: mfa, code: v.code })} />
      ) : (
        <ApiForm key="password" submit="Sign in" pending={pending}
          fields={[{ name: "email", label: "Email", type: "email", autoComplete: "email" },
            { name: "password", label: "Password", type: "password", autoComplete: "current-password" }]}
          onSubmit={(v) => submit("/auth/login", v)} />
      )}
      <p className="mt-4 flex justify-between text-sm text-primary">
        <Link href="/forgot-password">Forgot password?</Link><Link href="/register">Create account</Link>
      </p>
    </Card>
  );
}
