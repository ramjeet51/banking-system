"use client";
import * as React from "react";
import { Button } from "@/components/ui/button";

export interface Field {
  name: string; label: string;
  type?: "text" | "email" | "password" | "number" | "date" | "datetime-local" | "textarea" | "select" | "file";
  options?: { value: string | number; label: string }[];
  required?: boolean; defaultValue?: string | number; placeholder?: string;
  autoComplete?: string; hint?: string;
}

export const inputClass =
  "w-full rounded-xl border bg-background px-3 py-2.5 text-sm placeholder:text-muted-foreground";

/** Declarative form. The server validates everything; HTML attributes are only convenience. */
export function ApiForm({ fields, submit, onSubmit, pending }: {
  fields: Field[]; submit: string; pending?: boolean;
  onSubmit: (values: Record<string, string>, data: FormData, form: HTMLFormElement) => void;
}) {
  return (
    <form className="grid gap-3" onSubmit={(event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = new FormData(form);
      const values: Record<string, string> = {};
      data.forEach((v, k) => { if (typeof v === "string") values[k] = v; });
      onSubmit(values, data, form);
    }}>
      {fields.map(({ label, options, hint, type = "text", required = true, ...props }) => (
        <label key={props.name} className="grid gap-1.5 text-sm font-medium">
          {label}
          {type === "select" ? (
            <select {...props} required={required} className={inputClass}>
              {options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          ) : type === "textarea" ? (
            <textarea {...props} required={required} rows={4} className={inputClass} />
          ) : (
            <input {...props} type={type} required={required} className={inputClass}
              step={type === "number" ? "0.01" : undefined}
              min={type === "number" ? "0.01" : undefined}
              accept={type === "file" ? ".pdf,.png,.jpg,.jpeg" : undefined} />
          )}
          {hint && <span className="text-xs font-normal text-muted-foreground">{hint}</span>}
        </label>
      ))}
      <Button type="submit" disabled={pending} className="mt-2">{pending ? "Please wait…" : submit}</Button>
    </form>
  );
}
