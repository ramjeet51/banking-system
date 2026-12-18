"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage } from "@/services/api";

export function useApi<T>(url: string, enabled = true) {
  return useQuery({
    queryKey: [url],
    queryFn: async () => (await api.get<T>(url)).data,
    enabled,
  });
}

interface Call { method?: "post" | "put" | "delete"; url: string; body?: unknown; key?: string }

/** A write request: toasts the outcome and refreshes every query (balances change widely). */
export function useAction(success?: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ method = "post", url, body, key }: Call) =>
      (await api.request({ method, url, data: body,
        headers: key ? { "Idempotency-Key": key } : undefined })).data,
    onSuccess: () => {
      if (success) toast.success(success);
      return client.invalidateQueries();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
}
