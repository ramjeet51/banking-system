import type { Column } from "@/components/data-table";
import { Badge } from "@/components/ui/badge";
import type { Transaction } from "@/types";
import { dateTime, label, money } from "@/utils/format";

export const transactionColumns: Column<Transaction>[] = [
  { header: "Date", cell: (t) => <span className="whitespace-nowrap">{dateTime(t.created_at)}</span> },
  { header: "Details", cell: (t) => (
    <div><p className="font-medium">{t.description || label(t.type)}</p>
      <p className="text-xs text-muted-foreground">{label(t.type)} · {t.reference}</p>
      {t.failure_reason && <p className="text-xs text-destructive">{t.failure_reason}</p>}</div>) },
  { header: "Status", cell: (t) => <Badge value={t.status} /> },
  { header: "Amount", cell: (t) => <span className="font-semibold tabular-nums">{money(t.amount)}</span> },
];
