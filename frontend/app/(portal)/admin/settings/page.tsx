"use client";
import { ApiForm } from "@/components/form";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/widgets";
import { useAction, useApi } from "@/hooks/use-api";
import { label } from "@/utils/format";

export default function SystemSettings() {
  const { data } = useApi<Record<string, string>>("/admin/settings");
  const action = useAction("Setting saved");
  return (
    <>
      <PageHeader title="System settings" description="Changes apply immediately to new operations and are audited" />
      {!data && <Skeleton className="h-64" />}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data && Object.entries(data).map(([key, value]) => (
          <Card key={`${key}-${value}`}>
            <ApiForm submit="Save" fields={[{ name: "value", label: label(key.toLowerCase()), defaultValue: value }]}
              onSubmit={(body) => action.mutate({ method: "put", url: `/admin/settings/${key}`, body })} />
          </Card>
        ))}
      </div>
    </>
  );
}
