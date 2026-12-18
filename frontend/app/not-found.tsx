import Link from "next/link";

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-items-center text-center">
      <div><h1 className="text-4xl font-extrabold">Page not found</h1><Link href="/" className="text-primary">Go home</Link></div>
    </main>
  );
}
