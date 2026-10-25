import { Hono } from "hono";
import { publicRoutes } from "./routes/public.ts";
import { triageRoutes } from "./routes/triage.ts";

const app = new Hono<{ Bindings: Env }>();

app.get("/api/health", (c) => c.json({ ok: true }));
app.route("/api", publicRoutes);
app.route("/api", triageRoutes);

app.notFound((c) => c.json({ error: "not_found" }, 404));

app.onError((err, c) => {
  console.error("unhandled_error", { path: c.req.path, message: err.message });
  return c.json({ error: "internal_error" }, 500);
});

export default app;
