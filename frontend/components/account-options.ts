import type { Account } from "@/types";
import { label, maskAccount, money } from "@/utils/format";

/** Active savings/current accounts as select options. */
export const spendable = (accounts?: Account[]) =>
  (accounts ?? [])
    .filter((a) => a.status === "active" && a.account_type !== "fixed_deposit")
    .map((a) => ({ value: a.id, label: `${label(a.account_type)} ${maskAccount(a.account_number)} · ${money(a.available_balance)}` }));
