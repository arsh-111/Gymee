import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchBody } from "./load";

function serveHeader(binary: string): ReturnType<typeof vi.fn> {
  const fetchMock = vi.fn(async (url: string) =>
    url.endsWith(".json") ? new Response(JSON.stringify({ binary })) : new Response(new ArrayBuffer(4)),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("fetchBody", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("loads the binary named by the header from the same folder", async () => {
    const fetchMock = serveHeader("body-ef8d18e41e.bin");
    await fetchBody("/anatomy/body.json");
    expect(fetchMock).toHaveBeenLastCalledWith("/anatomy/body-ef8d18e41e.bin", expect.anything());
  });

  it.each(["../secret.bin", "https://evil.example/x.bin", "/etc/passwd", "..", "a/b.bin"])(
    "refuses a header that points outside its folder: %s",
    async (binary) => {
      const fetchMock = serveHeader(binary);
      await expect(fetchBody("/anatomy/body.json")).rejects.toThrow("bad file");
      expect(fetchMock).toHaveBeenCalledTimes(1);
    },
  );
});
