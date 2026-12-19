import tailwind from "@tailwindcss/vite";
import { seed, change, view } from "./domain.ts";
let state = seed(),
  sessions = new Map();
function setup(server) {
  server.middlewares.use("/api", async (req, res, next) => {
    if (req.url !== "/") return next();
    res.setHeader("Content-Type", "application/json");
    try {
      if (
        req.method !== "POST" ||
        req.headers["content-type"] !== "application/json" ||
        req.headers["sec-fetch-site"] === "cross-site"
      )
        throw Error("Invalid request");
      let raw = "";
      req.setEncoding("utf8");
      for await (let chunk of req) {
        raw += chunk;
        if (raw.length > 50000) throw Error("Too large");
      }
      let a = JSON.parse(raw),
        key = req.headers.authorization,
        r = sessions.get(key);
      if (
        a.type === "Login" &&
        Number.isInteger(a.role) &&
        a.role >= 0 &&
        a.role < 6 &&
        a.password === "demo1234"
      ) {
        key = crypto.randomUUID();
        r = a.role;
        sessions.set(key, r);
      } else if (a.type === "Logout") {
        sessions.delete(key);
        return res.end("{}");
      } else if (r === undefined) throw Error("Sign in again");
      else if (a.type !== "Read") {
        // Single process demo. No asynchronous work between snapshot and commit.
        let copy = structuredClone(state),
          slots = change(copy, r, a);
        if (slots) return res.end(JSON.stringify(slots));
        state = copy;
      }
      res.end(JSON.stringify({ key, ...view(state, r) }));
    } catch (e) {
      res.statusCode = 400;
      res.end(JSON.stringify({ error: e.message }));
    }
  });
}
export default {
  plugins: [
    tailwind(),
    { name: "demo", configureServer: setup, configurePreviewServer: setup },
  ],
  server: { host: "127.0.0.1" },
};
