"use client";
import { useRouter } from "next/navigation";
import * as React from "react";
import { ApiForm } from "@/components/form";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useAction } from "@/hooks/use-api";

export default function Register() {
  const router = useRouter();
  const [email, setEmail] = React.useState<string | null>(null);
  const register = useAction("We sent a verification code to your email");
  const verify = useAction("Email verified. Please sign in.");
  const resend = useAction("If verification is pending, a new code is on its way");
  return (
    <Card className="mx-auto max-w-sm">
      <h1 className="mb-4 text-2xl font-extrabold">{email ? "Verify your email" : "Create your account"}</h1>
      {email ? (
        <>
          <ApiForm key="otp" submit="Verify" pending={verify.isPending}
            fields={[{ name: "code", label: "Verification code", autoComplete: "one-time-code" }]}
            onSubmit={(v) => verify.mutate({ url: "/auth/verify-email", body: { email, code: v.code } },
              { onSuccess: () => router.push("/login") })} />
          <Button variant="ghost" size="sm" className="mt-2"
            onClick={() => resend.mutate({ url: "/auth/resend-code", body: { email } })}>Send a new code</Button>
        </>
      ) : (
        <ApiForm key="register" submit="Continue" pending={register.isPending}
          fields={[{ name: "full_name", label: "Full name", autoComplete: "name" },
            { name: "email", label: "Email", type: "email", autoComplete: "email" },
            { name: "phone", label: "Phone", autoComplete: "tel", hint: "10 to 15 digits, optional + prefix" },
            { name: "password", label: "Password", type: "password", autoComplete: "new-password", hint: "10+ characters with upper case, lower case and a number" }]}
          onSubmit={(body) => register.mutate({ url: "/auth/register", body }, { onSuccess: () => setEmail(body.email) })} />
      )}
    </Card>
  );
}
