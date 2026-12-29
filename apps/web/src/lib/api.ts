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

const REFRESH_ATTEMPT_KEY = "refresh-attempt";

let refreshing: Promise<boolean> | null = null;

async function askForNewSession(): Promise<boolean> {
  // Kept until the server answers. Asking again with the same key after a lost answer is a
  // repeat; without it, the server takes the old token for a stolen one and ends every session.
  const attempt = window.localStorage.getItem(REFRESH_ATTEMPT_KEY) ?? newIdempotencyKey();
  window.localStorage.setItem(REFRESH_ATTEMPT_KEY, attempt);
  const response = await fetch("/api/v1/auth/refresh", {
    method: "POST",
    credentials: "include",
    headers: { "X-Requested-With": "gymee", "Idempotency-Key": attempt },
  });
  if (response.status < 500) window.localStorage.removeItem(REFRESH_ATTEMPT_KEY);
  return response.ok;
}

async function refreshSession(): Promise<boolean> {
  // One refresh at a time: refresh tokens rotate, so parallel refreshes would fail.
  refreshing ??= askForNewSession().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

/** Send a request; if the short sign-in has run out, renew it once and send it again. */
async function fetchSignedIn(request: Request): Promise<Response> {
  // Copied before sending: the contents of a request can be read only once.
  const repeat = request.clone();
  const response = await fetch(request);
  if (response.status !== 401 || request.url.includes("/auth/")) return response;
  return (await refreshSession()) ? fetch(repeat) : response;
}

const headersMiddleware: Middleware = {
  onRequest({ request }) {
    const gymId = getActiveGymId();
    if (gymId) request.headers.set("X-Gym-Id", gymId);
    request.headers.set("X-Requested-With", "gymee");
    return request;
  },
};

export const api = createClient<paths>({
  baseUrl: "",
  credentials: "include",
  fetch: fetchSignedIn,
});
api.use(headersMiddleware);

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
