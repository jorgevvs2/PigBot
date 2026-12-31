import { afterEach, expect, test, vi } from "vitest";
import { demoFetch, READ_ONLY } from "./demo";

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
