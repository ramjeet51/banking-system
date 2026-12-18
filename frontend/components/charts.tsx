"use client";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { money } from "@/utils/format";

const axis = { tick: { fill: "hsl(var(--muted-foreground))", fontSize: 11 }, axisLine: false, tickLine: false };
const tooltip = { contentStyle: { background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", borderRadius: 12 } };
const compact = (v: number) => new Intl.NumberFormat("en", { notation: "compact" }).format(v);

export function CashFlowChart({ data }: { data: { month: string; income: string; expense: string }[] }) {
  const rows = data.map((d) => ({ month: d.month, "Money in": Number(d.income), "Money out": Number(d.expense) }));
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={rows}>
        <CartesianGrid vertical={false} stroke="hsl(var(--border))" />
        <XAxis dataKey="month" {...axis} /><YAxis width={45} tickFormatter={compact} {...axis} />
        <Tooltip {...tooltip} formatter={(v) => money(Number(v))} cursor={{ fill: "hsl(var(--muted))" }} />
        <Legend />
        <Bar dataKey="Money in" fill="hsl(var(--accent))" radius={[6, 6, 0, 0]} />
        <Bar dataKey="Money out" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function TrendChart({ data, field, currency }: {
  data: { date: string; [key: string]: string | number }[]; field: string; currency?: boolean;
}) {
  const rows = data.map((d) => ({ date: d.date.slice(5), value: Number(d[field]) }));
  return (
    <ResponsiveContainer width="100%" height={240}>
      <AreaChart data={rows}>
        <CartesianGrid vertical={false} stroke="hsl(var(--border))" />
        <XAxis dataKey="date" {...axis} /><YAxis width={45} tickFormatter={compact} {...axis} />
        <Tooltip {...tooltip} formatter={(v) => (currency ? money(Number(v)) : String(v))} />
        <Area type="monotone" dataKey="value" name={field} stroke="hsl(var(--primary))"
          fill="hsl(var(--primary))" fillOpacity={0.18} strokeWidth={2} />
      </AreaChart>
    </ResponsiveContainer>
  );
}
