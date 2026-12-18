"use client";
import { motion } from "framer-motion";
import { ArrowLeftRight, Banknote, Bell, ClipboardCheck, CreditCard, FileText, Gauge, Landmark, LifeBuoy,
  LogOut, Menu, ScrollText, Settings, ShieldAlert, Users, UserCog, Wallet, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import * as React from "react";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { useAction, useApi } from "@/hooks/use-api";
import { api, refreshSession } from "@/services/api";
import { useAuth } from "@/store/auth";
import type { Notification, Role } from "@/types";
import { cn } from "@/utils/cn";
import { dateTime } from "@/utils/format";

const NAV: Record<Role, [string, string, typeof Gauge][]> = {
  customer: [["/dashboard", "Dashboard", Gauge], ["/accounts", "My accounts", Wallet],
    ["/transactions", "Transactions", ScrollText], ["/transfer", "Transfer money", ArrowLeftRight],
    ["/beneficiaries", "Beneficiaries", Users], ["/loans", "Loans", Banknote], ["/cards", "Cards", CreditCard],
    ["/statements", "Statements", FileText], ["/support", "Support", LifeBuoy], ["/settings", "Settings", Settings]],
  employee: [["/employee/dashboard", "Dashboard", Gauge], ["/employee/verification", "Verification", ClipboardCheck],
    ["/employee/loans", "Loan approval", Banknote], ["/employee/tickets", "Customer issues", LifeBuoy],
    ["/settings", "Settings", Settings]],
  admin: [["/admin/dashboard", "Dashboard", Gauge], ["/admin/users", "Users", Users],
    ["/admin/employees", "Employees", UserCog], ["/admin/accounts", "Accounts", Wallet],
    ["/admin/transactions", "Transactions", ArrowLeftRight], ["/admin/fraud", "Fraud monitoring", ShieldAlert],
    ["/admin/reports", "Reports", FileText], ["/admin/logs", "Audit logs", ScrollText],
    ["/admin/settings", "System settings", Settings], ["/employee/verification", "Verification", ClipboardCheck],
    ["/settings", "My security", Settings]],
};

export const homeFor = (role: Role) =>
  role === "customer" ? "/dashboard" : `/${role === "admin" ? "admin" : "employee"}/dashboard`;

/** Route guard for UX only; the API enforces permissions on every request. */
function allowed(path: string, role: Role) {
  if (path.startsWith("/admin")) return role === "admin";
  if (path.startsWith("/employee")) return role !== "customer";
  if (path.startsWith("/settings")) return true;
  return role === "customer";
}

function Notifications() {
  const { data } = useApi<Notification[]>("/me/notifications");
  const read = useAction();
  const unread = data?.filter((n) => !n.is_read).length ?? 0;
  return (
    <Modal title="Notifications" trigger={
      <Button variant="ghost" size="sm" aria-label={`Notifications, ${unread} unread`} className="relative">
        <Bell size={16} />
        {unread > 0 && <span className="absolute right-1 top-0 rounded-full bg-destructive px-1 text-[10px] text-white">{unread}</span>}
      </Button>}>
      {unread > 0 && <Button size="sm" variant="outline" onClick={() => read.mutate({ url: "/me/notifications/read" })}>Mark all as read</Button>}
      <ul className="mt-3 divide-y">
        {data?.map((n) => (
          <li key={n.id} className="py-3">
            <p className={cn("text-sm", !n.is_read && "font-bold")}>{n.title}</p>
            <p className="text-sm text-muted-foreground">{n.message}</p>
            <p className="text-xs text-muted-foreground">{dateTime(n.created_at)}</p>
          </li>
        ))}
        {data?.length === 0 && <li className="py-6 text-center text-sm text-muted-foreground">No notifications</li>}
      </ul>
    </Modal>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, clear } = useAuth();
  const path = usePathname();
  const router = useRouter();
  const [open, setOpen] = React.useState(false);

  React.useEffect(() => {
    if (!user) void refreshSession().then((ok) => { if (!ok) router.replace("/login"); });
  }, [user, router]);
  React.useEffect(() => {
    if (user && !allowed(path, user.role)) router.replace(homeFor(user.role));
  }, [user, path, router]);
  React.useEffect(() => setOpen(false), [path]);

  if (!user || !allowed(path, user.role)) {
    return <div className="mx-auto max-w-5xl space-y-4 p-8"><Skeleton className="h-10" /><Skeleton className="h-64" /></div>;
  }

  async function signOut() {
    try { await api.post("/auth/logout"); } finally {
      clear();
      window.location.assign("/login"); // full reload drops every cached query
    }
  }

  return (
    <div className="aurora min-h-dvh lg:pl-64">
      <aside className={cn("fixed inset-y-0 left-0 z-40 w-64 flex-col border-r bg-card p-4 lg:flex",
        open ? "flex shadow-2xl" : "hidden")}>
        <div className="mb-6 flex items-center justify-between">
          <Link href={homeFor(user.role)} className="flex items-center gap-2 text-lg font-extrabold">
            <Landmark className="text-primary" /> {process.env.NEXT_PUBLIC_BANK_NAME}
          </Link>
          <Button variant="ghost" size="sm" className="lg:hidden" aria-label="Close menu" onClick={() => setOpen(false)}><X size={16} /></Button>
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto">
          {NAV[user.role].map(([href, text, Icon]) => (
            <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}
              className={cn("flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted",
                path.startsWith(href) && "bg-primary/10 text-primary")}>
              <Icon size={17} /> {text}
            </Link>
          ))}
        </nav>
        <Button variant="ghost" onClick={signOut}><LogOut size={16} /> Sign out</Button>
      </aside>
      <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b bg-background/80 px-4 backdrop-blur lg:px-8">
        <Button variant="ghost" size="sm" className="lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}><Menu size={18} /></Button>
        <p className="hidden text-sm text-muted-foreground lg:block">Signed in as <b className="text-foreground">{user.full_name}</b></p>
        <div className="flex items-center gap-1"><ThemeToggle /><Notifications /></div>
      </header>
      <motion.main key={path} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
        className="mx-auto max-w-6xl p-4 lg:p-8">{children}</motion.main>
    </div>
  );
}
