import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  chmod,
  copyFile,
  mkdir,
  mkdtemp,
  readFile,
  rm,
} from "node:fs/promises";
import { join, resolve } from "node:path";
import { tmpdir } from "node:os";

test("SDK packaging ignores source permissions", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "maple-package-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const cwd = join(dir, "apps", "maple-web");
  await mkdir(join(cwd, "dist"), { recursive: true });
  for (const file of [
    "../../LICENSE",
    "../../NOTICE",
    "package.json",
    "PLATFORM.md",
    "NETWORKS.md",
  ])
    await copyFile(file, join(cwd, file));
  for (const name of [
    "stream",
    "channels",
    "forms",
    "networks",
    "network",
    "supervisor",
    "cards",
    "peers",
    "providers",
    "inference",
    "inference-worker",
    "gpu",
    "wasm",
    "ticket-model",
    "sdk",
    "fleet",
    "agents",
    "agent-worker",
    "outbox",
  ])
    for (const ext of ["js", "d.ts"]) {
      const path = "dist/" + name + "." + ext;
      await copyFile(path, join(cwd, path));
    }
  const { version } = JSON.parse(await readFile("package.json", "utf8"));
  async function pack(mode) {
    await chmod(join(cwd, "dist/sdk.js"), mode);
    execFileSync(process.execPath, [resolve("pack-sdk.mjs")], {
      cwd,
      stdio: "pipe",
    });
    return readFile(join(cwd, "dist", "maple-web-" + version + ".tgz"));
  }
  assert.ok((await pack(0o600)).equals(await pack(0o644)));
  const name = join(cwd, "dist", "maple-web-" + version + ".tgz");
  const entries = execFileSync("tar", ["-tzf", name], { encoding: "utf8" })
    .trim()
    .split(/\r?\n/);
  const manifest = JSON.parse(
    execFileSync("tar", ["-xOzf", name, "package/package.json"], {
      encoding: "utf8",
    }),
  );
  assert.deepEqual(manifest.exports["./fleet"], {
    types: "./fleet.d.ts",
    import: "./fleet.js",
  });
  for (const file of [
    "NETWORKS.md",
    "networks.js",
    "networks.d.ts",
    "fleet.js",
    "fleet.d.ts",
  ])
    assert.ok(entries.includes("package/" + file), file);
  assert.ok(!entries.some((file) => /\.pem$|desk\.js$/.test(file)));
});
