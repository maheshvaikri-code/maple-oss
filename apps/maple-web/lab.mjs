// Disposable local TLS rehearsal. Never change the host's certificate store.
import { execFileSync } from "node:child_process";
import {
  createHash,
  generateKeyPairSync,
  randomBytes,
  X509Certificate,
} from "node:crypto";
import { once } from "node:events";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { createServer } from "node:https";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";
import { catalog, json, model, schema, tools } from "./lab-services.mjs";
import { snapshot, types, policy } from "./deploy.mjs";

async function tls(host) {
  const dir = await mkdtemp(join(tmpdir(), "maple-site-"));
  try {
    await writeFile(
      join(dir, "tls.ini"),
      [
        "[req]",
        "distinguished_name=dn",
        "prompt=no",
        "x509_extensions=ext",
        "[dn]",
        "CN=" + host,
        "[ext]",
        "subjectAltName=DNS:" + host,
        "extendedKeyUsage=serverAuth",
      ].join("\n") + "\n",
    );
    execFileSync(
      "openssl",
      [
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-keyout",
        "key",
        "-out",
        "cert",
        "-days",
        "1",
        "-config",
        "tls.ini",
      ],
      { cwd: dir, timeout: 12000, stdio: "pipe" },
    );
    return {
      key: await readFile(join(dir, "key")),
      cert: await readFile(join(dir, "cert")),
    };
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}
async function submit(req, res, handler) {
  if (req.headers["content-type"] !== "application/json")
    return res.writeHead(415).end();
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    if ((size += chunk.length) > 8192) return res.writeHead(413).end();
    chunks.push(chunk);
  }
  const data = JSON.parse(
    new TextDecoder("utf-8", { fatal: true }).decode(Buffer.concat(chunks)),
  );
  return handler(data, res, req.headers);
}

export async function launchLab(site, pin, { qwen = false } = {}) {
  if (!pin || typeof qwen !== "boolean")
    throw Error("A trusted external public key is required");
  const files = await snapshot(site, pin);
  if (!files.has("live.html")) throw Error("Build a connected-capable bundle");
  const servers = [],
    certificates = [],
    pins = [];
  const nonce = randomBytes(32).toString("hex");
  const keys = generateKeyPairSync("ed25519");
  const config = {
    schema,
    qwen,
    nonce,
    publicKey: keys.publicKey
      .export({ type: "spki", format: "der" })
      .toString("base64"),
  };
  const close = async () =>
    Promise.all(
      servers.map(
        (s) =>
          new Promise((resolve) => {
            s.close(() => resolve());
            s.closeAllConnections();
          }),
      ),
    );
  async function bind(host, path, handler) {
    const credentials = await tls(host);
    certificates.push(credentials.cert);
    const key = new X509Certificate(credentials.cert).publicKey.export({
      format: "der",
      type: "spki",
    });
    pins.push(createHash("sha256").update(key).digest("base64"));
    const desk = host === "desk.localhost";
    const server = createServer(
      {
        ...credentials,
        minVersion: "TLSv1.2",
        requestTimeout: 10000,
        headersTimeout: 8000,
      },
      (req, res) => {
        const authority = host + ":" + req.socket.localPort;
        const fail = (code) => res.writeHead(code).end();
        const csp = desk
          ? policy.replace(
              "connect-src 'self'",
              "connect-src 'self' " +
                config.peerOrigin +
                " " +
                config.mcpOrigin,
            )
          : "default-src 'none'; frame-ancestors 'none'";
        res.setHeader("Content-Security-Policy", csp);
        res.setHeader("Cache-Control", "no-store");
        res.setHeader("X-Content-Type-Options", "nosniff");
        res.setHeader("Referrer-Policy", "no-referrer");
        res.setHeader(
          "Permissions-Policy",
          "camera=(), microphone=(), geolocation=()",
        );
        if (req.headers.host !== authority) return fail(403);
        if (req.url === path) {
          if (!config.origin || req.headers.origin !== config.origin)
            return fail(403);
          if (!desk) {
            res.setHeader("Access-Control-Allow-Origin", config.origin);
            res.setHeader("Vary", "Origin");
            res.setHeader("Access-Control-Expose-Headers", "Mcp-Session-Id");
            if (req.method === "OPTIONS") {
              res.setHeader("Access-Control-Allow-Methods", "POST");
              res.setHeader(
                "Access-Control-Allow-Headers",
                "Content-Type,Mcp-Session-Id,MCP-Protocol-Version",
              );
              return res.writeHead(204).end();
            }
          }
          if (req.method !== "POST") return fail(405);
          submit(req, res, handler).catch(() => {
            if (!res.headersSent) fail(400);
            else res.destroy();
          });
          return;
        }
        if (!desk) return fail(404);
        res.setHeader("Cross-Origin-Resource-Policy", "same-origin");
        if (!["GET", "HEAD"].includes(req.method)) return fail(405);
        if (req.url === "/profile.json") {
          if (req.headers["sec-fetch-site"] !== "same-origin") return fail(403);
          return json(res, config);
        }
        if (req.url === "/favicon.ico") return fail(204);
        const file = req.url === "/" ? "live.html" : req.url.slice(1);
        if (!req.url.startsWith("/") || !files.has(file)) return fail(404);
        res.writeHead(200, {
          "content-type": types["." + file.split(".").pop()] ?? "text/plain",
        });
        res.end(files.get(file));
      },
    );
    server.maxConnections = 32;
    server.setTimeout(35000, (socket) => socket.destroy());
    servers.push(server);
    server.listen(0, "127.0.0.1");
    await once(server, "listening");
    return "https://" + host + ":" + server.address().port;
  }
  try {
    config.peerOrigin = await bind(
      "partner.localhost",
      "/delegate",
      catalog(keys.privateKey),
    );
    config.mcpOrigin = await bind("tools.localhost", "/mcp", tools());
    config.origin = await bind("desk.localhost", "/draft", model(qwen, nonce));
    return {
      origin: config.origin,
      peerOrigin: config.peerOrigin,
      mcpOrigin: config.mcpOrigin,
      spki: pins.join(","),
      certificates,
      close,
    };
  } catch (err) {
    await close();
    throw err;
  }
}

async function main() {
  const { positionals, values } = parseArgs({
    allowPositionals: true,
    options: {
      public: { type: "string" },
      qwen: { type: "boolean" },
      open: { type: "boolean" },
      help: { type: "boolean" },
    },
  });
  const usage = "node lab.mjs SITE --public PUBLIC_PEM [--qwen] [--open]";
  if (values.help) return console.log(usage);
  if (positionals.length !== 1 || !values.public) throw Error(usage);
  const lab = await launchLab(positionals[0], values.public, {
    qwen: values.qwen,
  });
  let browser;
  const stop = async () => {
    await browser?.close();
    await lab.close();
  };
  process.once("SIGTERM", stop);
  process.once("SIGINT", stop);
  console.log("Private desk", lab.origin, "temporary TLS pins", lab.spki);
  if (values.open) {
    try {
      const { chromium } = await import("playwright");
      browser = await chromium.launch({
        channel: "chrome",
        headless: false,
        args: [
          "--ignore-certificate-errors-spki-list=" + lab.spki,
          "--no-proxy-server",
        ],
      });
      browser.once("disconnected", () => void lab.close());
      const page = await browser.newPage();
      page.once("close", () => void browser.close());
      await page.goto(lab.origin);
    } catch (e) {
      await stop();
      throw e;
    }
  }
}
if (
  process.argv[1] &&
  pathToFileURL(resolve(process.argv[1])).href === import.meta.url
)
  main().catch((e) => {
    console.error(e.message);
    process.exitCode = 1;
  });
