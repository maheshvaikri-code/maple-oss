#!/usr/bin/env node
// Local static deployment. The signing key and verifier's pin belong outside the bundle.
import {
  createHash,
  createPrivateKey,
  createPublicKey,
  generateKeyPairSync,
  sign,
  verify,
} from "node:crypto";
import { once } from "node:events";
import { constants } from "node:fs";
import { mkdir, open, readdir, realpath, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { dirname, extname, join } from "node:path";
import { parseArgs } from "node:util";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { validateNetwork } from "./dist/network.js";

const starter = {
  version: 1,
  name: "support-desk",
  timeoutMs: 15000,
  maxSteps: 8,
  maxTokens: 2048,
  nodes: [
    { id: "route", capability: "classify", after: [] },
    { id: "policy", capability: "policy", after: [] },
    { id: "draft", capability: "draft", after: ["route", "policy"] },
  ],
  output: "draft",
};
const modules = [
  "desk",
  "network",
  "stream",
  "channels",
  "forms",
  "networks",
  "providers",
  "peers",
  "supervisor",
  "cards",
  "sdk",
  "agents",
  "agent-worker",
  "outbox",
  "inference",
  "inference-worker",
  "gpu",
  "wasm",
  "ticket-model",
];
const sources = new Map([
  ["LICENSE", "../../LICENSE"],
  ["NOTICE", "../../NOTICE"],
  ["index.html", "networks/index.html"],
  ["desk.css", "networks/desk.css"],
  ...modules.map((name) => [name + ".js", "dist/" + name + ".js"]),
]);
const json = (value) => Buffer.from(JSON.stringify(value, null, 2) + "\n");
const maxConfigBytes = 64 * 1024;
const maxAssetBytes = 1024 * 1024;

async function read(file, limit = maxAssetBytes) {
  const handle = await open(
    file,
    constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK,
  );
  try {
    const stat = await handle.stat();
    if (!stat.isFile() || !stat.size || stat.size > limit)
      throw new Error("Expected a non-empty regular file within size limits");
    const buffer = Buffer.alloc(stat.size + 1);
    const { bytesRead } = await handle.read(buffer);
    if (bytesRead !== stat.size)
      throw new Error("Incomplete read or file changed during read");
    return buffer.subarray(0, bytesRead);
  } finally {
    await handle.close();
  }
}

function parseNetwork(bytes) {
  let graph;
  try {
    graph = validateNetwork(
      JSON.parse(new TextDecoder("utf8", { fatal: true }).decode(bytes)),
    );
  } catch (cause) {
    throw new Error(
      "Invalid network.json. Check graph structure and budgets.",
      { cause },
    );
  }
  for (const node of graph.nodes) {
    if (!["classify", "policy", "draft", "echo"].includes(node.capability))
      throw new Error("Unsupported capability in network.json");
  }
  return graph;
}

async function writeNew(dir, files) {
  await mkdir(dir, { mode: 0o700 });
  for (const [name, data] of files)
    await writeFile(join(dir, name), data, { flag: "wx", mode: 0o600 });
}

async function keygen(dir) {
  const { publicKey, privateKey } = generateKeyPairSync("ed25519");
  await writeNew(dir, [
    ["private.pem", privateKey.export({ type: "pkcs8", format: "pem" })],
    ["public.pem", publicKey.export({ type: "spki", format: "pem" })],
  ]);
}

async function loadKey(path, isPublic) {
  const pem = await read(path, maxConfigBytes);
  if (isPublic && !pem.toString().startsWith("-----BEGIN PUBLIC KEY-----"))
    throw new Error("Expected an Ed25519 public key");
  const key = isPublic ? createPublicKey(pem) : createPrivateKey(pem);
  if (key.asymmetricKeyType !== "ed25519") throw new Error("Expected Ed25519");
  return key;
}

const connectedAssets = new Map([
  ["live.html", "networks/live.html"],
  ["live.css", "networks/live.css"],
  ["live.js", "dist/live.js"],
]);
function manifest(graph, signed) {
  return json({
    version: 1,
    name: graph.name,
    entry: "desk.js",
    network: "network.json",
    signature: signed ? "Ed25519" : "none",
  });
}

function integrity(files) {
  const sha256 = {};
  for (const [name, data] of files)
    sha256[name] = createHash("sha256").update(data).digest("hex");
  return json({ version: 1, sha256 });
}

async function build(graph, out, keyPath) {
  const files = new Map();
  for (const [name, source] of [...sources, ...connectedAssets])
    files.set(name, await read(new URL(source, import.meta.url)));
  const network = json(graph);
  if (network.length > maxConfigBytes)
    throw new Error("Formatted network exceeds 64 KiB");
  files.set("network.json", network);
  files.set("agent-manifest.json", manifest(graph, Boolean(keyPath)));
  const hashes = integrity(files);
  files.set("integrity.json", hashes);
  if (keyPath)
    files.set(
      "integrity.sig",
      sign(null, hashes, await loadKey(keyPath, false)),
    );
  await writeNew(out, files);
}

export async function snapshot(dir, pin) {
  // Derive names and signing mode locally. Bundle metadata never chooses paths or a trust root.
  const entries = await readdir(dir, { withFileTypes: true });
  // Recognize the exact historical v1 asset inventory for previously signed sites.
  const modern = entries.some((e) => e.name === "live.html");
  const legacyOmissions = new Set(["stream.js", "forms.js", "channels.js"]);
  const assets = modern
    ? [...sources.keys(), ...connectedAssets.keys()]
    : [...sources.keys()].filter((name) => !legacyOmissions.has(name));
  const names = [...assets, "network.json", "agent-manifest.json"];
  const expected = new Set([...names, "integrity.json"]);
  if (pin) expected.add("integrity.sig");
  if (
    entries.length !== expected.size ||
    entries.some((entry) => !entry.isFile() || !expected.has(entry.name))
  )
    throw new Error("Unexpected bundle contents. Check files and --public.");
  const files = new Map();
  for (const name of names)
    files.set(
      name,
      await read(
        join(dir, name),
        name.endsWith(".json") ? maxConfigBytes : maxAssetBytes,
      ),
    );
  const hashes = await read(join(dir, "integrity.json"), maxConfigBytes);
  if (!integrity(files).equals(hashes))
    throw new Error("Bundle integrity mismatch");
  if (pin) {
    if (dirname(await realpath(pin)) === (await realpath(dir)))
      throw new Error("Pin must be outside bundle");
    const signature = await read(join(dir, "integrity.sig"), 64);
    if (!verify(null, hashes, await loadKey(pin, true), signature))
      throw new Error("Invalid bundle signature");
    files.set("integrity.sig", signature);
  }
  const graph = parseNetwork(files.get("network.json"));
  if (!manifest(graph, Boolean(pin)).equals(files.get("agent-manifest.json")))
    throw new Error("Invalid manifest or signing mode");
  files.set("integrity.json", hashes);
  return files;
}

export const policy = [
  "default-src 'none'",
  "script-src 'self' 'wasm-unsafe-eval'",
  "worker-src 'self'",
  "style-src 'self'",
  "connect-src 'self'",
  "img-src 'self'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join("; ");
export const types = {
  ".js": "text/javascript",
  ".html": "text/html",
  ".css": "text/css",
  ".json": "application/json",
  ".sig": "application/octet-stream",
};

export async function serve(files, port) {
  const host = "127.0.0.1";
  const routes = new Map([
    ["/", "index.html"],
    ...Array.from(files.keys(), (name) => ["/" + name, name]),
  ]);
  const server = createServer((req, res) => {
    res.setHeader("Content-Security-Policy", policy);
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader("Cross-Origin-Resource-Policy", "same-origin");
    res.setHeader("Referrer-Policy", "no-referrer");
    if (req.headers.host !== host + ":" + req.socket.localPort)
      return res.writeHead(403).end();
    if (!["GET", "HEAD"].includes(req.method))
      return res.writeHead(405, { Allow: "GET, HEAD" }).end();
    if (req.url === "/favicon.ico") return res.writeHead(204).end();
    const name = routes.get(req.url);
    if (!name) return res.writeHead(404).end();
    const data = files.get(name);
    res.setHeader("Content-Type", types[extname(name)] ?? "text/plain");
    res.setHeader("Content-Length", data.length);
    res.end(data);
  });
  server.listen(port, host);
  await once(server, "listening");
  console.log(`http://${host}:${server.address().port}/`);
}

const usage =
  "node deploy.mjs init DIR | keygen DIR | validate DIR | build DIR OUT [--key PRIVATE_PEM] | verify OUT [--public PUBLIC_PEM] | serve OUT [--public PUBLIC_PEM] [--port PORT]";
async function main([command, ...args]) {
  if (command === "--help") return console.log(usage);
  const options = {};
  if (command === "build") options.key = { type: "string" };
  if (command === "serve" || command === "verify")
    options.public = { type: "string" };
  if (command === "serve") options.port = { type: "string", default: "4185" };
  const { positionals, values, tokens } = parseArgs({
    args,
    options,
    allowPositionals: true,
    tokens: true,
  });
  const flags = tokens
    .filter((token) => token.kind === "option")
    .map((token) => token.name);
  if (new Set(flags).size !== flags.length) throw new Error("Duplicate option");
  if (
    positionals.length !== (command === "build" ? 2 : 1) ||
    [...positionals, ...Object.values(values)].some((value) => !value.trim())
  )
    throw new Error(usage);
  const [dir, out] = positionals;
  switch (command) {
    case "init":
      return writeNew(dir, [["network.json", json(starter)]]);
    case "keygen":
      return keygen(dir);
    case "validate":
    case "build": {
      const graph = parseNetwork(
        await read(join(dir, "network.json"), maxConfigBytes),
      );
      if (command === "build") return build(graph, out, values.key);
      return console.log("Valid network");
    }
    case "verify":
      await snapshot(dir, values.public);
      return console.log(
        values.public
          ? "Verified Ed25519 signature and integrity"
          : "Verified integrity only (unsigned)",
      );
    case "serve":
      if (!/^\d{1,5}$/.test(values.port) || Number(values.port) > 65535)
        throw new Error("Expected port 0–65535");
      return serve(await snapshot(dir, values.public), Number(values.port));
    default:
      throw new Error(usage);
  }
}

if (
  process.argv[1] &&
  pathToFileURL(resolve(process.argv[1])).href === import.meta.url
)
  try {
    await main(process.argv.slice(2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
