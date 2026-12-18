import { cn } from "@/utils/cn";
import { label } from "@/utils/format";

const GOOD = ["active", "completed", "verified", "resolved"];
const WAIT = ["pending", "processing", "submitted", "under_review", "in_progress", "open", "medium"];
const BAD = ["failed", "blocked", "rejected", "frozen", "high", "disabled"];

export function Badge({ value }: { value: string }) {
  return (
    <span className={cn("inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold bg-muted",
      GOOD.includes(value) && "bg-accent/15 text-accent",
      WAIT.includes(value) && "bg-amber-500/15 text-amber-700 dark:text-amber-300",
      BAD.includes(value) && "bg-destructive/15 text-destructive")}>
      {label(value)}
    </span>
  );
}
