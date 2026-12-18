"use client";
import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import * as React from "react";
import { Button } from "./button";

export function Modal({ title, trigger, children, open, onOpenChange }: {
  title: string; trigger?: React.ReactNode; children: React.ReactNode;
  open?: boolean; onOpenChange?: (open: boolean) => void;
}) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      {trigger && <D.Trigger asChild>{trigger}</D.Trigger>}
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm animate-in fade-in" />
        <D.Content aria-describedby={undefined}
          className="fixed left-1/2 top-1/2 z-50 max-h-[90dvh] w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-2xl border bg-card p-6 shadow-2xl animate-in zoom-in-95">
          <div className="mb-4 flex items-center justify-between">
            <D.Title className="text-lg font-bold">{title}</D.Title>
            <D.Close asChild><Button variant="ghost" size="sm" aria-label="Close"><X size={16} /></Button></D.Close>
          </div>
          {children}
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
