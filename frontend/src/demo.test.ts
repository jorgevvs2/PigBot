import { afterEach, expect, test, vi } from "vitest";
import { DEMO_TODAY, demoFetch, READ_ONLY } from "./demo";

afterEach(() => vi.unstubAllGlobals());

test("answers with the recording, and refuses changes and unknown paths", async () => {
  const load = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("offline"))
    .mockResolvedValueOnce(new Response(null, { status: 404 }))
    .mockImplementation(async () => Response.json({ me: { username: "demo" }, voucher: null }));
  vi.stubGlobal("fetch", load);

  // A failed load is not kept: the next attempt downloads again.
  await expect(demoFetch("GET", "me")).rejects.toThrow();
  await expect(demoFetch("GET", "me")).rejects.toThrow();
  expect(await (await demoFetch("GET", "me")).json()).toEqual({ username: "demo" });

  expect(await (await demoFetch("GET", "voucher")).json()).toBeNull();
  expect(load).toHaveBeenCalledTimes(3);

  expect((await demoFetch("GET", "toString")).status).toBe(404);
  for (const method of ["POST", "PUT", "DELETE"]) {
    const refused = await demoFetch(method, "me");
    expect(refused.status).toBe(403);
    expect(await refused.json()).toEqual({ detail: READ_ONLY });
  }
});

test("finds paths with accents and spaces, encoded or not", async () => {
  const entries = { "cards/Itaú/entries": ["a"], "cards/Mercado Pago/entries": ["b"] };
  vi.stubGlobal("fetch", async () => Response.json(entries));
  vi.resetModules();
  const fresh = await import("./demo");

  for (const [card, expected] of [["Itaú", ["a"]], ["Mercado Pago", ["b"]]] as const) {
    for (const key of [card, encodeURIComponent(card)]) {
      const response = await fresh.demoFetch("GET", `cards/${key}/entries`);
      expect(await response.json()).toEqual(expected);
    }
  }
  expect((await fresh.demoFetch("GET", "cards/100%/entries")).status).toBe(404);
});

test("has the day of the design as today", () => expect(DEMO_TODAY).toBe("2026-10-18"));
