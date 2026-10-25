import { Hono } from "hono";
import { publicRoutes } from "./routes/public";

const app = new Hono<{ Bindings: Env }>();

app.get("/api/health", (c) => c.json({ ok: true }));
app.route("/api", publicRoutes);

app.notFound((c) => c.json({ error: "not_found" }, 404));

app.onError((err, c) => {
  console.error("unhandled_error", { path: c.req.path, message: err.message });
  return c.json({ error: "internal_error" }, 500);
});

export default app;
