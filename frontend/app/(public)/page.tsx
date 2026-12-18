"use client";
import { motion } from "framer-motion";
import { ArrowLeftRight, Banknote, CreditCard, Fingerprint, LineChart, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

const FEATURES = [
  [ArrowLeftRight, "Transfers", "Send money now or schedule it daily, weekly or monthly."],
  [CreditCard, "Card control", "Block and unblock your cards the moment you need to."],
  [Banknote, "Loans", "See your EMI before you apply and track every step."],
  [ShieldCheck, "Two-factor security", "Authenticator codes, device alerts and session control."],
  [LineChart, "Clear insights", "Cash flow at a glance with exportable statements."],
  [Fingerprint, "Private by design", "Sensitive data is encrypted and every action is logged."],
] as const;

export default function Landing() {
  return (
    <>
      <section className="grid items-center gap-10 py-6 lg:grid-cols-2">
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
          <h1 className="text-4xl font-extrabold leading-tight tracking-tight sm:text-6xl">
            Banking that keeps <span className="bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent">pace with you</span>
          </h1>
          <p className="mt-5 max-w-lg text-lg text-muted-foreground">
            Accounts, payments, cards and loans in one place, with security you can see and control.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="lg"><Link href="/register">Open an account</Link></Button>
            <Button asChild size="lg" variant="outline"><Link href="/login">Sign in</Link></Button>
          </div>
        </motion.div>
        {/* The gradient stays visible if the remote image cannot load. */}
        <div role="img" aria-label="Person paying online with a bank card"
          className="relative h-80 rounded-3xl bg-gradient-to-br from-primary/40 to-accent/40 bg-cover bg-center lg:h-[26rem]"
          style={{ backgroundImage: `url(${process.env.NEXT_PUBLIC_HERO_IMAGE_URL}), linear-gradient(135deg, hsl(var(--primary)), hsl(var(--accent)))` }}>
          <motion.div animate={{ y: [0, -8, 0] }} transition={{ repeat: Infinity, duration: 5 }}
            className="glass absolute -bottom-6 left-4 rounded-2xl p-4">
            <p className="text-xs text-muted-foreground">Sample balance</p>
            <p className="text-2xl font-extrabold">₹ 2,48,560.00</p>
          </motion.div>
        </div>
      </section>
      <section className="mt-20 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map(([Icon, title, text], i) => (
          <motion.div key={title} initial={{ opacity: 0, y: 16 }} whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }} transition={{ delay: i * 0.05 }} whileHover={{ y: -4 }}>
            <Card className="h-full">
              <Icon className="mb-3 text-primary" />
              <h2 className="font-bold">{title}</h2>
              <p className="mt-1 text-sm text-muted-foreground">{text}</p>
            </Card>
          </motion.div>
        ))}
      </section>
    </>
  );
}
