import { createSignal, onSettled } from "solid-js";

export type Role = "employee" | "manager" | "hr" | "admin";
export type User = { id: string; name: string; email: string; role: Role; team: string; manager_id: string | null; active: number };
export type Person = User & { manager: string | null; pto_taken: number; sick_taken: number };
export type LeaveRequest = {
  id: number; employee_id: string; name: string; team: string; start: string; end: string; kind: string;
  reason: string; status: string; days: number; can_decide: boolean; decided_by_name: string | null;
};

export const ROLE_LABEL: Record<Role, string> = { employee: "Employee", manager: "Manager", hr: "HR", admin: "Admin" };

export async function api<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const res = await fetch("/api" + path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 401 && !location.pathname.startsWith("/login")) location.href = "/login/";
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the values and try again.");
  return data as T;
}

/** Load a GET endpoint once the component is on screen. Returns the data, an error message and a reload function. */
export function useLoad<T>(path: string) {
  const [data, setData] = createSignal<T | null>(null);
  const [error, setError] = createSignal("");
  const reload = () => api<T>(path).then(setData, (e) => setError(e.message));
  onSettled(() => {
    reload();
  });
  return [data, error, reload] as const;
}

export const day = (iso: string) =>
  new Date(iso + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export const form = (e: SubmitEvent) => {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget as HTMLFormElement)) as Record<string, string>;
};
