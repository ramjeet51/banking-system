"use client";
import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import * as React from "react";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function PageHeader({ title, description, actions }: {
  title: string; description?: string; actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">{title}</h1>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Stat({ title, value, icon: Icon, index = 0 }: {
  title: string; value?: React.ReactNode; icon: LucideIcon; index?: number;
}) {
  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.05 }}>
      <Card>
        <div className="flex items-center justify-between text-muted-foreground">
          <span className="text-sm">{title}</span><Icon size={18} />
        </div>
        {value === undefined ? <Skeleton className="mt-3 h-8 w-24" />
          : <p className="mt-2 text-2xl font-extrabold tabular-nums">{value}</p>}
      </Card>
    </motion.div>
  );
}
