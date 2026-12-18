import { Card } from "@/components/ui/card";

export default function About() {
  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <div>
        <h1 className="text-4xl font-extrabold">About us</h1>
        <p className="mt-4 text-muted-foreground">
          We are building a digital bank where every balance is traceable, every action is recorded
          and customers stay in control of their own security.
        </p>
        <div className="mt-6 grid gap-3">
          {[["Clarity", "Plain language and visible fees."], ["Safety", "Layered checks on every movement of money."],
            ["Access", "Works well on any screen, in light or dark."]].map(([t, d]) => (
            <Card key={t}><h2 className="font-bold">{t}</h2><p className="text-sm text-muted-foreground">{d}</p></Card>
          ))}
        </div>
      </div>
      <div role="img" aria-label="A team working together" className="min-h-72 rounded-3xl bg-cover bg-center"
        style={{ backgroundImage: `url(${process.env.NEXT_PUBLIC_ABOUT_IMAGE_URL}), linear-gradient(135deg, hsl(var(--primary)), hsl(var(--accent)))` }} />
    </div>
  );
}
