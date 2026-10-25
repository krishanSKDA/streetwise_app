import type { MiddlewareHandler } from "hono";

type LimiterName = "TRIAGE_LIMITER" | "REPORT_LIMITER";

export function clientAddress(headers: Headers): string {
  return headers.get("cf-connecting-ip") ?? "unknown";
}

// Per-address limit using a Workers rate limiting binding (limits live in wrangler.jsonc).
export function rateLimit(name: LimiterName): MiddlewareHandler<{ Bindings: Env }> {
  return async (c, next) => {
    const { success } = await c.env[name].limit({ key: clientAddress(c.req.raw.headers) });
    if (!success) {
      console.warn("rate_limited", { limiter: name, path: c.req.path });
      c.header("Retry-After", "60");
      return c.json({ error: "rate_limited", message: "Too many requests from this address. Try again in a minute." }, 429);
    }
    await next();
  };
}
