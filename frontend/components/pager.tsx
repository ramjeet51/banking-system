import { Button } from "@/components/ui/button";

export function Pager({ page, size, total, onChange }: {
  page: number; size: number; total?: number; onChange: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil((total ?? 0) / size));
  return (
    <div className="mt-4 flex items-center justify-end gap-3 text-sm">
      <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>Previous</Button>
      Page {page} of {pages}
      <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>Next</Button>
    </div>
  );
}
