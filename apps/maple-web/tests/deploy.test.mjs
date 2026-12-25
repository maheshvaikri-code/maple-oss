import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import {
  existsSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  rmSync,
  statSync,
  symlinkSync,
  unlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const cli = fileURLToPath(new URL("../deploy.mjs", import.meta.url));
const pin = ["--public", "keys/public.pem"];
const signed = ["build", "src", "out", "--key", "keys/private.pem"];

function fixture(t) {
  const cwd = mkdtempSync(join(tmpdir(), "maple-deploy-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  function run(...args) {
    const result = spawnSync(process.execPath, [cli, ...args], {
      cwd,
      encoding: "utf8",
      timeout: 5000,
    });
    assert.ifError(result.error);
    assert.doesNotMatch(result.stdout + result.stderr, /BEGIN PRIVATE KEY/);
    return result;
  }
  function ok(...args) {
    const result = run(...args);
    assert.equal(result.status, 0, result.stderr);
  }
  function reject(...args) {
    const result = run(...args);
    assert.equal(result.status, 1, result.stdout);
    assert.ok(result.stderr);
  }
  ok("init", "src");
  return { cwd, ok, reject, path: (name) => join(cwd, name) };
}

test("init is exclusive and invalid networks never produce output", (t) => {
  const { ok, reject, path } = fixture(t);
  reject("init", "src");
  ok("validate", "src");
  const file = path("src/network.json");
  const graph = JSON.parse(readFileSync(file));
  assert.equal(graph.name, "support-desk");
  assert.deepEqual(
    graph.nodes.map((n) => n.capability),
    ["classify", "policy", "draft"],
  );
  graph.nodes[0].capability = "echo";
  writeFileSync(file, JSON.stringify(graph));
  ok("validate", "src");
  graph.nodes[0].capability = "remote";
  writeFileSync(file, JSON.stringify(graph));
  reject("validate", "src");
  reject("build", "src", "out");
  writeFileSync(file, '{"private":"sensitive"');
  reject("build", "src", "out");
  assert.equal(existsSync(path("out")), false);
});

test("unsigned build is deterministic and contains only the deployment files", (t) => {
  const { ok, reject, path } = fixture(t);
  writeFileSync(path("src/.env"), "exclude");
  ok("build", "src", "out");
  ok("build", "src", "second");
  ok("verify", "out");
  const files = [
    "LICENSE",
    "NOTICE",
    "network.json",
    "agent-manifest.json",
    "index.html",
    "live.html",
    "live.css",
    "live.js",
    "desk.css",
    "integrity.json",
    ...[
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
    ].map((n) => n + ".js"),
  ];
  assert.deepEqual(readdirSync(path("out")).sort(), files.sort());
  for (const name of files)
    assert.deepEqual(
      readFileSync(path("out/" + name)),
      readFileSync(path("second/" + name)),
    );
  ok("keygen", "keys");
  reject("verify", "out", ...pin);
  reject("verify", "out", "--public", "");
  reject("serve", "out", "--port", "65536");
  reject("build", "src", "out");
  writeFileSync(path("out/extra"), "");
  reject("verify", "out");
  unlinkSync(path("out/extra"));
  unlinkSync(path("out/network.json"));
  reject("verify", "out");
  symlinkSync(path("second/network.json"), path("out/network.json"));
  reject("verify", "out");
});

test("signed builds require the correct external pin and reject changed bytes and downgrade", (t) => {
  const { ok, reject, path } = fixture(t);
  ok("keygen", "keys");
  reject("keygen", "keys");
  if (process.platform !== "win32")
    assert.equal(statSync(path("keys/private.pem")).mode & 0o077, 0);
  ok("keygen", "other");
  ok(...signed);
  ok("verify", "out", ...pin);
  reject("verify", "out");
  reject("verify", "out", "--public", "other/public.pem");
  reject("verify", "out", "--public", "other/public.pem", ...pin);
  reject("verify", "out", "--public", "keys/private.pem");
  const script = path("out/desk.js");
  const original = readFileSync(script);
  writeFileSync(script, "changed");
  reject("verify", "out", ...pin);
  reject("serve", "out", ...pin, "--port", "0");
  writeFileSync(script, original);
  writeFileSync(path("out/integrity.sig"), Buffer.alloc(64));
  reject("verify", "out", ...pin);
  unlinkSync(path("out/integrity.sig"));
  reject("verify", "out", ...pin);
  reject("verify", "out");
});

test(
  "loopback serves the verified snapshot and rejects unlisted paths and writes",
  { timeout: 10000 },
  async (t) => {
    const { ok, path, cwd } = fixture(t);
    ok("keygen", "keys");
    ok(...signed);
    const child = spawn(
      process.execPath,
      [cli, "serve", "out", ...pin, "--port", "0"],
      {
        cwd,
        stdio: ["ignore", "pipe", "inherit"],
      },
    );
    const closed = once(child, "close");
    t.after(async () => {
      child.kill();
      await closed;
    });
    const lines = createInterface({ input: child.stdout });
    const { value: url } = await lines[Symbol.asyncIterator]().next();
    assert.match(url, /^http:\/\/127\.0\.0\.1:[1-9]\d*\/$/);
    const script = path("out/desk.js");
    const original = readFileSync(script, "utf8");
    writeFileSync(script, "changed");
    const response = await fetch(url + "desk.js");
    assert.equal(await response.text(), original);
    assert.match(response.headers.get("content-type"), /javascript/);
    assert.equal((await fetch(url + "favicon.ico")).status, 204);
    const page = await fetch(url);
    assert.equal(
      await page.text(),
      readFileSync(path("out/index.html"), "utf8"),
    );
    const policy = page.headers.get("content-security-policy");
    for (const directive of [
      "default-src 'none'",
      "script-src 'self' 'wasm-unsafe-eval'",
      "worker-src 'self'",
      "style-src 'self'",
      "connect-src 'self'",
    ])
      assert.ok(policy.includes(directive));
    assert.doesNotMatch(policy, /https?:|'unsafe-eval'|'unsafe-inline'/);
    assert.equal((await fetch(url + "..%2Fkeys%2Fprivate.pem")).status, 404);
    assert.equal((await fetch(url, { method: "POST" })).status, 405);
  },
);
