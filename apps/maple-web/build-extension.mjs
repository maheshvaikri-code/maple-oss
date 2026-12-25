import { execFileSync } from "node:child_process";
import { copyFile } from "node:fs/promises";

const root = new URL("./", import.meta.url);
execFileSync(process.execPath, ["node_modules/typescript/bin/tsc", "-p", "extension"], {
  cwd: root,
  stdio: "inherit",
});
for (const file of ["manifest.json", "popup.html", "popup.css"]) {
  await copyFile(new URL("extension/" + file, root), new URL("dist/extension/" + file, root));
}
