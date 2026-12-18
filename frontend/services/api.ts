import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { useAuth } from "@/store/auth";
import type { TokenResponse } from "@/types";
import { randomId } from "@/utils/uuid";

const baseURL = process.env.NEXT_PUBLIC_API_URL;

export const api = axios.create({ baseURL, withCredentials: true, timeout: 20000 });

const cookie = (name: string) =>
  document.cookie.split("; ").find((c) => c.startsWith(`${name}=`))?.slice(name.length + 1);

function deviceId(): string {
  try {
    let id = localStorage.getItem("device-id");
    if (!id) localStorage.setItem("device-id", (id = randomId()));
    return id;
  } catch {
    return "";
  }
}

api.interceptors.request.use((config) => {
  const token = useAuth.getState().token;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  config.headers["X-Device-Id"] = deviceId();
  return config;
});

let refreshing: Promise<boolean> | null = null;

async function rotate(): Promise<boolean> {
  const csrf = cookie("csrf_token");
  if (!csrf) return false;
  try {
    const { data } = await axios.post<TokenResponse>(`${baseURL}/auth/refresh`, null, {
      withCredentials: true,
      headers: { "X-CSRF-Token": csrf },
    });
    useAuth.getState().setSession(data.access_token!, data.user!);
    return true;
  } catch {
    useAuth.getState().clear();
    return false;
  }
}

/** One refresh at a time, also across tabs: refresh tokens are single-use. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    if (navigator.locks) return await navigator.locks.request("token-refresh", rotate);
    return rotate();
  })().finally(() => (refreshing = null));
  return refreshing;
}

api.interceptors.response.use(undefined, async (error: AxiosError) => {
  const config = error.config as InternalAxiosRequestConfig & { retried?: boolean };
  const isLogin = config?.url?.startsWith("/auth/login");
  if (error.response?.status === 401 && config && !config.retried && !isLogin) {
    config.retried = true;
    if (await refreshSession()) return api(config);
  }
  return Promise.reject(error);
});

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return (error.response?.data as { message?: string })?.message ?? error.message;
  }
  return "Something went wrong";
}

export async function download(url: string, filename: string) {
  const { data } = await api.get(url, { responseType: "blob" });
  const href = URL.createObjectURL(data);
  const link = Object.assign(document.createElement("a"), { href, download: filename });
  link.click();
  URL.revokeObjectURL(href);
}
