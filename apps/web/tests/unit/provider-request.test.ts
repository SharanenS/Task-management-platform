import test from "node:test";
import assert from "node:assert/strict";
import type { APIRequestContext } from "@playwright/test";
import { providerClient } from "../e2e/provider-request.ts";
type Client = Pick<APIRequestContext, "fetch" | "dispose">;
const origin = "http://127.0.0.1:8180";
test("provider credentials never leave the exact configured origin", async () => {
  let created = false;
  const client = providerClient(origin, async () => {
    created = true;
    throw Error("must not create");
  });
  for (const url of [
    "http://127.0.0.1:8181/token",
    "https://foreign.invalid/token",
    "http://user:private@127.0.0.1:8180/token",
  ])
    await assert.rejects(
      () => client(url, { headers: { Authorization: "private-bearer" } }),
      /origin rejected/,
    );
  assert.equal(created, false);
});
test("provider transport retains the five-second zero-retry policy and disposes responses", async () => {
  let disposed = false;
  const fake = {
    fetch: async (_url: string, options: Record<string, unknown>) => {
      assert.equal(options.timeout, 5000);
      assert.equal(options.maxRetries, 0);
      assert.equal(options.maxRedirects, 0);
      assert.equal(options.data, "field=value");
      return {
        body: async () => Buffer.from('{"saved":true}'),
        headers: () => ({ location: "owned-record" }),
        ok: () => true,
        status: () => 200,
      };
    },
    dispose: async () => {
      disposed = true;
    },
  } as unknown as Client;
  const response = await providerClient(origin, async () => fake)(
    origin + "/token",
    { method: "POST", body: new URLSearchParams({ field: "value" }) },
  );
  assert.equal(disposed, true);
  assert.deepEqual(await response.json(), { saved: true });
  assert.equal(response.headers.get("Location"), "owned-record");
});
test("caller aborts dispose the provider client and never expose credential-rich errors", async () => {
  const controller = new AbortController();
  let disposed = 0;
  const fake = {
    fetch: async () => {
      controller.abort();
      throw Error("https://provider.invalid/token?password=private-value");
    },
    dispose: async () => {
      disposed++;
    },
  } as unknown as Client;
  await assert.rejects(
    () =>
      providerClient(origin, async () => fake)(origin + "/token", {
        signal: controller.signal,
      }),
    (error) => {
      assert(error instanceof Error);
      assert.equal(error.name, "TimeoutError");
      assert.equal(error.message.includes("private-value"), false);
      assert.equal(error.message.includes("https://"), false);
      return true;
    },
  );
  assert(disposed >= 1);
});
