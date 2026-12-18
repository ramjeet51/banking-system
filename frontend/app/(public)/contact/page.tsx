"use client";
import { ApiForm } from "@/components/form";
import { Card } from "@/components/ui/card";
import { useAction } from "@/hooks/use-api";

export default function Contact() {
  const send = useAction("Message sent. We will reply by email.");
  return (
    <Card className="mx-auto max-w-lg">
      <h1 className="mb-4 text-2xl font-extrabold">Contact us</h1>
      <ApiForm submit="Send message" pending={send.isPending}
        fields={[{ name: "email", label: "Email", type: "email" }, { name: "subject", label: "Subject" },
          { name: "message", label: "Message", type: "textarea", hint: "At least 10 characters. Never include passwords or card numbers." }]}
        onSubmit={(body, _, form) => send.mutate({ url: "/public/contact", body }, { onSuccess: () => form.reset() })} />
    </Card>
  );
}
