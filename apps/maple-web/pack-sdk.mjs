// Package only the browser library. Never include a workspace, profile or environment.
import { execFileSync } from "node:child_process";
import { copyFile, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const staging = await mkdtemp(join(tmpdir(), "maple-sdk-"));
try {
  const { name, version, license } = JSON.parse(await readFile("package.json", "utf8"));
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
          "./agents": { types: "./agents.d.ts", import: "./agents.js" },
        },
      },
      null,
      2,
    ),
  );
  for (const name of ["sdk", "agents", "agent-worker", "outbox"]) {
    for (const ext of ["js", "d.ts"]) {
      const file = name + "." + ext;
      await copyFile("dist/" + file, join(staging, file));
    }
  }
  for (const file of ["LICENSE", "NOTICE"])
    await copyFile("../../" + file, join(staging, file));
  await copyFile("PLATFORM.md", join(staging, "README.md"));
  execFileSync(
    "npm",
    ["pack", "--offline", "--ignore-scripts", "--pack-destination", resolve("dist")],
    { cwd: staging, stdio: "inherit" },
  );
} finally {
  await rm(staging, { recursive: true, force: true });
}
