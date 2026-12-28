import { createServer, type IncomingMessage } from "node:http";
import type { AddressInfo } from "node:net";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/lib/api";

type Seen = { path: string; body: string; key: string | undefined };
type Reply = number | "lost";

/** A real server, so requests behave as in a browser: a body can be sent only once. */
async function listen(reply: (request: Seen, count: number) => Reply) {
  const seen: Seen[] = [];
  const server = createServer(async (request: IncomingMessage, response) => {
    let body = "";
    for await (const chunk of request) body += chunk;
    const one = {
      path: request.url ?? "",
      body,
      key: request.headers["idempotency-key"] as string | undefined,
    };
    seen.push(one);
    const status = reply(one, seen.filter((s) => s.path === one.path).length);
    if (status === "lost") return request.socket.destroy();
    response
      .writeHead(status, { "Content-Type": "application/json" })
      .end(status === 204 ? "" : "{}");
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const baseUrl = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const realFetch = globalThis.fetch;
  vi.stubGlobal("fetch", (input: string | Request, init?: RequestInit) =>
    realFetch(typeof input === "string" ? baseUrl + input : input, init),
  );
  return { seen, baseUrl, close: () => server.close() };
}

const REFRESH = "/api/v1/auth/refresh";
const SAVE = "/api/v1/me/consents/location";

describe("a session that needs renewing", () => {
  let site: Awaited<ReturnType<typeof listen>>;
  const save = () => api.PUT(SAVE, { baseUrl: site.baseUrl, body: { is_given: true } });

  beforeEach(() => {
    const kept = new Map<string, string>();
    vi.stubGlobal("window", {
      localStorage: {
        getItem: (key: string) => kept.get(key) ?? null,
        setItem: (key: string, value: string) => void kept.set(key, value),
        removeItem: (key: string) => void kept.delete(key),
      },
    });
  });
  afterEach(() => {
    site.close();
    vi.unstubAllGlobals();
  });

  it("sends a save again, with its contents, after renewing", async () => {
    site = await listen(({ path }, count) => (path === REFRESH ? 200 : count === 1 ? 401 : 204));
    const { response } = await save();
    expect(response.status).toBe(204);
    const saves = site.seen.filter((request) => request.path === SAVE);
    expect(saves.map((request) => request.body)).toEqual([
      '{"is_given":true}',
      '{"is_given":true}',
    ]);
  });

  it("asks again with the same key when the answer was lost, and a new key after that", async () => {
    site = await listen(({ path }, count) =>
      path === REFRESH ? (count === 1 ? "lost" : 200) : count % 2 ? 401 : 204,
    );
    await expect(save()).rejects.toThrow();
    // The lost try left the count of saves odd; this one is refused, renewed and repeated.
    await api.GET("/api/v1/me", { baseUrl: site.baseUrl });
    await api.GET("/api/v1/plans", { baseUrl: site.baseUrl });
    const keys = site.seen.filter((request) => request.path === REFRESH).map(({ key }) => key);
    expect(keys).toHaveLength(3);
    expect(keys[0]).toBeTruthy();
    expect(keys[1]).toBe(keys[0]);
    expect(keys[2]).not.toBe(keys[0]);
  });
});
