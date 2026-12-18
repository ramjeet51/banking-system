const currency = process.env.NEXT_PUBLIC_CURRENCY || "INR";
const locale = process.env.NEXT_PUBLIC_LOCALE || "en-IN";

export const money = (value: string | number) =>
  new Intl.NumberFormat(locale, { style: "currency", currency }).format(Number(value));

export const dateTime = (value: string) =>
  new Date(value).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });

export const label = (value: string) =>
  value.replace(/[._]/g, " ").replace(/^\w/, (c) => c.toUpperCase());

export const maskAccount = (value: string) => `•••• ${value.slice(-4)}`;
