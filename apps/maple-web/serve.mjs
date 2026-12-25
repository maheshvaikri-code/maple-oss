import { once } from "node:events";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { pathToFileURL } from "node:url";

const host = "127.0.0.1";
const policy = [
  "default-src 'none'",
  "script-src 'self'",
  "style-src 'self'",
  "worker-src 'self'",
  "connect-src 'none'",
  "base-uri 'none'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "form-action 'none'",
].join("; ");

async function loadAssets() {
  const assets = new Map();
  const files = [
    ["/", "public/index.html", "text/html"],
    ["/desk", "public/platform.html", "text/html"],
    ["/platform.css", "public/platform.css", "text/css"],
    ["/widget.css", "public/widget.css", "text/css"],
    ["/observe.css", "public/observe.css", "text/css"],
    ["/style.css", "public/style.css", "text/css"],
  ];
  for (const name of [
    "inference",
    "inference-worker",
    "gpu",
    "wasm",
    "ticket-model",
    "agents",
    "agent-worker",
    "sdk",
    "platform",
    "outbox",
    "app",
    "evaluate",
    "observe",
    "panel",
    "history",
    "checks",
    "worker",
    "runtime",
    "types",
    "local",
    "protocol",
    "widget",
  ]) {
    files.push([`/dist/${name}.js`, `dist/${name}.js`, "text/javascript"]);
  }
  for (const [route, file, type] of files) {
    const data = await readFile(new URL(file, import.meta.url));
    assets.set(route, { data, type });
  }
  return assets;
}

/** Serve one build snapshot on IPv4 loopback. Pass port 0 for an ephemeral test port. */
export async function start(port = 4173) {
  const assets = await loadAssets();
  const server = createServer((req, res) => {
    const csp =
      req.url === "/dist/inference-worker.js"
        ? policy.replace("script-src 'self'", "script-src 'self' 'wasm-unsafe-eval'")
        : policy;
    res.setHeader("Content-Security-Policy", csp);
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader("Cross-Origin-Resource-Policy", "same-origin");
    res.setHeader("Referrer-Policy", "no-referrer");

    if (req.headers.host !== host + ":" + req.socket.localPort) return res.writeHead(403).end();
    if (req.method !== "GET" && req.method !== "HEAD") {
      return res.writeHead(405, { Allow: "GET, HEAD" }).end();
    }
    const asset = assets.get(req.url);
    if (!asset) return res.writeHead(404).end();
    res.setHeader("Content-Type", asset.type + "; charset=utf-8");
    res.setHeader("Content-Length", asset.data.length);
    res.end(asset.data);
  });
  server.listen(port, host);
  await once(server, "listening");
  return server;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const server = await start();
  console.log(`MAPLE Web running at http://${host}:${server.address().port}/`);
}
