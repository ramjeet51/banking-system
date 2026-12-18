"use client";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useApi } from "@/hooks/use-api";
import { money } from "@/utils/format";

export default function Pricing() {
  const { data } = useApi<{ fd_rate: string; transfer_fee: string }>("/public/info");
  const plans = [
    ["Savings", "For everyday money", ["Free internal transfers", "Debit card", "PDF statements"]],
    ["Current", "For business cash flow", ["Overdraft facility", "Scheduled payments", "Debit card"]],
    ["Fixed deposit", "For money you can leave", [data ? `${data.fd_rate}% a year` : "Fixed yearly rate", "3 to 120 months", "Early closure returns principal"]],
  ] as const;
  return (
    <>
      <h1 className="text-4xl font-extrabold">Simple pricing</h1>
      <div className="mt-2 text-muted-foreground">
        {data ? `External transfers cost ${money(data.transfer_fee)} each.` : <Skeleton className="h-5 w-64" />}
      </div>
      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {plans.map(([name, tag, points]) => (
          <Card key={name} className="flex flex-col">
            <h2 className="text-xl font-bold">{name}</h2>
            <p className="text-sm text-muted-foreground">{tag}</p>
            <ul className="my-5 flex-1 space-y-2 text-sm">{points.map((p) => <li key={p}>✓ {p}</li>)}</ul>
            <Button asChild variant="outline"><Link href="/register">Get started</Link></Button>
          </Card>
        ))}
      </div>
    </>
  );
}
