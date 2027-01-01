import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import {
  chmodSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  renameSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const release = fileURLToPath(new URL("../releases.mjs", import.meta.url));
const deploy = fileURLToPath(new URL("../deploy.mjs", import.meta.url));
const pin = ["--public", "keys/public.pem"];

function fixture(t) {
  const cwd = mkdtempSync(join(tmpdir(), "maple-releases-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const path = (...parts) => join(cwd, ...parts);
  function run(status, cli, ...args) {
    const result = spawnSync(process.execPath, [cli, ...args], {
      cwd,
      timeout: 5000,
      encoding: "utf8",
    });
    assert.ifError(result.error);
    assert.doesNotMatch(result.stdout + result.stderr, /BEGIN PRIVATE KEY/);
    assert.equal(result.status, status, result.stderr || result.stdout);
    if (status) assert.ok(result.stderr);
    return result.stdout;
  }
  const build = (...args) => run(0, deploy, ...args);
  const ok = (...args) => JSON.parse(run(0, release, ...args, ...pin));
  const reject = (...args) => run(1, release, ...args);
  const state = () => readFileSync(path("store", "selection.json"), "utf8");
  build("keygen", "keys");
  build("init", "src");
  build("build", "src", "one", "--key", "keys/private.pem");
  const network = path("src", "network.json");
  writeFileSync(network, JSON.stringify({ ...JSON.parse(readFileSync(network)), name: "second" }));
  build("build", "src", "two", "--key", "keys/private.pem");
  return { cwd, path, ok, reject, state, build };
}

test("install, upgrade and reversible rollback retain immutable loopback snapshots", async (t) => {
  const { cwd, path, ok, reject, state } = fixture(t);
  const first = ok("install", "store", "one");
  assert.equal(first.previous, null);
  assert.match(first.current, /^[a-f0-9]{64}$/);
  reject("rollback", "store", ...pin);
  reject("install", "store", "two", ...pin);
  assert.deepEqual(JSON.parse(state()), first);
  const second = ok("upgrade", "store", "two");
  assert.equal(second.previous, first.current);
  assert.notEqual(second.current, first.current);
  writeFileSync(path("two", "network.json"), "changed");
  const child = spawn(process.execPath, [release, "serve", "store", ...pin, "--port", "0"], {
    cwd,
    stdio: ["ignore", "pipe", "inherit"],
  });
  const closed = once(child, "close");
  t.after(async () => {
    child.kill();
    await closed;
  });
  const lines = createInterface({ input: child.stdout });
  const [url] = await once(lines, "line", { signal: AbortSignal.timeout(5000) });
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+\/$/);
  assert.equal((await (await fetch(url + "network.json")).json()).name, "second");
  assert.equal((await fetch(url + "selection.json")).status, 404);
  assert.deepEqual(ok("rollback", "store"), {
    ...first,
    previous: second.current,
  });
  assert.equal((await (await fetch(url + "network.json")).json()).name, "second");
  assert.deepEqual(ok("rollback", "store"), second);
});

test("reject missing, replaced or duplicate pin, unsigned assets, links and changes", (t) => {
  const { path, ok, reject, state, build } = fixture(t);
  build("keygen", "other");
  build("build", "src", "foreign", "--key", "other/private.pem");
  build("build", "src", "unsigned");
  reject("install", "store", "one");
  reject("install", "store", "one", ...pin, ...pin);
  reject("install", "store", "unsigned", ...pin);
  assert.equal(existsSync(path("store")), false);
  ok("install", "store", "one");
  const before = state();
  const contents = readdirSync(path("store"));
  reject("upgrade", "store", "foreign", ...pin);
  reject("upgrade", "store", "foreign", "--public", "other/public.pem");
  reject("upgrade", "store", "one", ...pin);
  symlinkSync(path("two"), path("alias"));
  reject("upgrade", "store", "alias", ...pin);
  renameSync(path("two", "desk.js"), path("script"));
  symlinkSync(path("script"), path("two", "desk.js"));
  reject("upgrade", "store", "two", ...pin);
  renameSync(path("script"), path("two", "desk.js"));
  writeFileSync(path("two", "desk.js"), "changed");
  reject("upgrade", "store", "two", ...pin);
  assert.equal(state(), before);
  assert.deepEqual(readdirSync(path("store")), contents);
});

test("an invalid current release cannot serve but a verified rollback can recover", (t) => {
  const { path, ok, reject, state } = fixture(t);
  const first = ok("install", "store", "one");
  const second = ok("upgrade", "store", "two");
  const script = path("store", second.current, "desk.js");
  chmodSync(script, 0o600);
  writeFileSync(script, "tampered");
  reject("serve", "store", ...pin, "--port", "0");
  assert.equal(ok("rollback", "store").current, first.current);
  const before = state();
  reject("rollback", "store", ...pin);
  reject("upgrade", "store", "two", ...pin);
  assert.equal(state(), before);
});

test("refuse writer contention, unsafe metadata and signed release substitution", (t) => {
  const { path, ok, reject, state } = fixture(t);
  const first = ok("install", "store", "one");
  const before = state();
  const lock = path("store", ".lock");
  mkdirSync(lock);
  reject("upgrade", "store", "two", ...pin);
  assert.equal(state(), before);
  assert.ok(existsSync(lock));
  rmSync(lock, { recursive: true });
  writeFileSync(path("store", "selection.json"), JSON.stringify({ ...first, current: "../one" }));
  reject("serve", "store", ...pin, "--port", "0");
  writeFileSync(path("store", "selection.json"), before);
  renameSync(path("store", first.current), path("saved"));
  renameSync(path("two"), path("store", first.current));
  reject("serve", "store", ...pin, "--port", "0");
  reject("upgrade", "store", "one", ...pin);
  assert.equal(state(), before);
});
