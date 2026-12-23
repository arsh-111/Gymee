/**
 * The one way screens talk to the API. Types come from the generated client (B5).
 * Cookies carry the session; the X-Requested-With header is required by the API on
 * every change, which a cross-site form cannot send (B11).
 */
import createClient, { type Middleware } from "openapi-fetch";
import type { paths } from "@gymee/api-client";
import { t, hasMessage } from "@/lib/i18n";

const ACTIVE_GYM_KEY = "active-gym-id";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    public readonly field: string | null,
    public readonly details?: Record<string, unknown>,
  ) {
    super(code);
  }

  /** Translated sentence for the screen; never the server's raw message (B5). */
  get userMessage(): string {
    const key = `errors.${this.code}`;
    return hasMessage(key) ? t(key) : t("errors.server_error");
  }
}

export function getActiveGymId(): string | null {
  return typeof window === "undefined" ? null : window.localStorage.getItem(ACTIVE_GYM_KEY);
}

export function setActiveGymId(gymId: string | null): void {
  if (gymId) window.localStorage.setItem(ACTIVE_GYM_KEY, gymId);
  else window.localStorage.removeItem(ACTIVE_GYM_KEY);
}

let refreshing: Promise<boolean> | null = null;

async function refreshSession(): Promise<boolean> {
  // One refresh at a time: refresh tokens rotate, so parallel refreshes would fail.
  refreshing ??= fetch("/api/v1/auth/refresh", {
    method: "POST",
    credentials: "include",
    headers: { "X-Requested-With": "gymee" },
  })
    .then((response) => response.ok)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

const sessionMiddleware: Middleware = {
  onRequest({ request }) {
    const gymId = getActiveGymId();
    if (gymId) request.headers.set("X-Gym-Id", gymId);
    request.headers.set("X-Requested-With", "gymee");
    return request;
  },
  async onResponse({ request, response }) {
    if (response.status !== 401 || request.url.includes("/auth/")) return response;
    if (!(await refreshSession())) return response;
    return fetch(request);
  },
};

export const api = createClient<paths>({ baseUrl: "", credentials: "include" });
api.use(sessionMiddleware);

type Result<T> = { data?: T; error?: unknown; response: Response };

/** Return the data or throw an ApiError with the shared error shape. */
export function unwrap<T>(result: Result<T>): T {
  if (result.error !== undefined || !result.response.ok) {
    const body = (result.error ?? {}) as {
      code?: string;
      field?: string | null;
      details?: Record<string, unknown>;
    };
    throw new ApiError(
      result.response.status,
      body.code ?? "server_error",
      body.field ?? null,
      body.details,
    );
  }
  return result.data as T;
}

/** A fresh key for any call that creates money or a visit (B5). */
export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

/**
 * Send one file as multipart form data. The generated types describe a file field as a
 * string (OpenAPI "binary"), so the File is passed through `bodySerializer` untouched.
 */
export function fileBody<K extends string>(field: K, file: File) {
  return {
    body: { [field]: file as unknown as string } as Record<K, string>,
    bodySerializer: (body: Record<K, string>) => {
      const form = new FormData();
      form.append(field, body[field] as unknown as Blob);
      return form;
    },
  };
}
