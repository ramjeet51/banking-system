"use client";
import { motion } from "framer-motion";
import { Landmark } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";

const LINKS = [["/about", "About"], ["/pricing", "Pricing"], ["/faq", "FAQ"], ["/contact", "Contact"]];

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <div className="aurora min-h-dvh">
      <header className="sticky top-0 z-30 border-b bg-background/75 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link href="/" className="flex items-center gap-2 text-lg font-extrabold">
            <Landmark className="text-primary" /> {process.env.NEXT_PUBLIC_BANK_NAME}
          </Link>
          <nav className="order-last flex w-full gap-5 text-sm font-medium text-muted-foreground sm:order-none sm:w-auto">
            {LINKS.map(([href, text]) => (
              <Link key={href} href={href} className={path === href ? "text-foreground" : "hover:text-foreground"}>{text}</Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <ThemeToggle />
            <Button asChild variant="ghost" size="sm"><Link href="/login">Sign in</Link></Button>
            <Button asChild size="sm"><Link href="/register">Open account</Link></Button>
          </div>
        </div>
      </header>
      <motion.main key={path} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="mx-auto max-w-6xl px-4 py-12">
        {children}
      </motion.main>
      <footer className="border-t py-8 text-center text-sm text-muted-foreground">
        © {new Date().getFullYear()} {process.env.NEXT_PUBLIC_BANK_NAME}. Demonstration software, not a licensed bank.
      </footer>
    </div>
  );
}
