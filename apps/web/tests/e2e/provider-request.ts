import { request, type APIRequestContext } from "@playwright/test";
export type ProviderRequestOptions = {
  method?: string;
  headers?: Record<string, string>;
  body?: string | URLSearchParams;
  signal?: AbortSignal;
};
type Client = Pick<APIRequestContext, "fetch" | "dispose">;
export function providerClient(
  expectedOrigin: string,
  createContext: () => Promise<Client> = () =>
    request.newContext({ timeout: 5000 }),
) {
  const origin = new URL(expectedOrigin);
  if (origin.origin !== expectedOrigin || origin.username || origin.password)
    throw new Error("Invalid configured provider origin");
  return async (address: string, options: ProviderRequestOptions = {}) => {
    const target = new URL(address);
    if (target.origin !== expectedOrigin || target.username || target.password)
      throw new Error("Provider request origin rejected");
    if (options.signal?.aborted)
      throw new DOMException("Provider request aborted", "TimeoutError");
    const context = await createContext();
    const abort = () => {
      void context.dispose().catch(() => {});
    };
    options.signal?.addEventListener("abort", abort, { once: true });
    try {
      if (options.signal?.aborted)
        throw new DOMException("Provider request aborted", "TimeoutError");
      const headers = { ...options.headers };
      const body =
        options.body instanceof URLSearchParams
          ? options.body.toString()
          : options.body;
      if (options.body instanceof URLSearchParams)
        headers["Content-Type"] = "application/x-www-form-urlencoded";
      const response = await context.fetch(address, {
        method: options.method ?? "GET",
        headers,
        data: body,
        timeout: 5000,
        maxRetries: 0,
        maxRedirects: 0,
      });
      const content = await response.body();
      const values = new Map(
        Object.entries(response.headers()).map(([key, value]) => [
          key.toLowerCase(),
          value,
        ]),
      );
      return {
        ok: response.ok(),
        status: response.status(),
        headers: {
          get: (name: string) => values.get(name.toLowerCase()) ?? null,
        },
        json: async () => JSON.parse(content.toString("utf8")),
        text: async () => content.toString("utf8"),
      };
    } catch (error) {
      if (options.signal?.aborted || /timeout|timed out/i.test(String(error)))
        throw new DOMException("Provider request timed out", "TimeoutError");
      const category =
        String(error).match(
          /\b(EACCES|ECONNRESET|ETIMEDOUT|ECONNREFUSED)\b/,
        )?.[1] ?? "unavailable";
      throw new Error(`Provider request failed: ${category}`);
    } finally {
      options.signal?.removeEventListener("abort", abort);
      try {
        await context.dispose();
      } catch {
        throw new Error("Provider client disposal failed");
      }
    }
  };
}
export type ProviderResponse = Awaited<
  ReturnType<ReturnType<typeof providerClient>>
>;
