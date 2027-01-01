// Package only the browser library. Never include a workspace, profile or environment.
import { execFileSync } from "node:child_process";
import {
  chmod,
  readdir,
  copyFile,
  mkdtemp,
  readFile,
  rm,
  writeFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const staging = await mkdtemp(join(tmpdir(), "maple-sdk-"));
try {
  const { name, version, license } = JSON.parse(
    await readFile("package.json", "utf8"),
  );
  await writeFile(
    join(staging, "package.json"),
    JSON.stringify(
      {
        name,
        version,
        license,
        type: "module",
        private: true,
        exports: {
          ".": { types: "./sdk.d.ts", import: "./sdk.js" },
          "./fleet": { types: "./fleet.d.ts", import: "./fleet.js" },
          "./networks": { types: "./networks.d.ts", import: "./networks.js" },
          "./agents": { types: "./agents.d.ts", import: "./agents.js" },
        },
      },
      null,
      2,
    ),
  );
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
  ]) {
    for (const ext of ["js", "d.ts"]) {
      const file = name + "." + ext;
      await copyFile("dist/" + file, join(staging, file));
    }
  }
  for (const file of ["LICENSE", "NOTICE"])
    await copyFile("../../" + file, join(staging, file));
  await copyFile("NETWORKS.md", join(staging, "NETWORKS.md"));
  await copyFile("PLATFORM.md", join(staging, "README.md"));
  // Normalize only the library copies inside the private staging directory.
  for (const file of await readdir(staging))
    await chmod(join(staging, file), 0o644);
  execFileSync(
    "npm",
    [
      "pack",
      "--offline",
      "--ignore-scripts",
      "--pack-destination",
      resolve("dist"),
    ],
    { cwd: staging, stdio: "inherit" },
  );
} finally {
  await rm(staging, { recursive: true, force: true });
}
