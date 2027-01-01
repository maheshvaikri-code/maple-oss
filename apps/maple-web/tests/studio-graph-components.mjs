import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";

const button = (box, name) =>
  box.getByRole("button", { name, exact: true, disabled: false });
const press = (box, name) => button(box, name).press("Enter");
const visit = async (page, name) =>
  (await studioPage(page, name)).press("Enter");

async function reflow(box, label) {
  const page = box.page();
  for (const theme of ["light", "dark"]) {
    await page.emulateMedia({ colorScheme: theme });
    await page.waitForFunction(
      (t) => document.documentElement.dataset.theme === t,
      theme,
    );
    for (const [width, zoom] of [
      [1440, 1],
      [1280, 1],
      [390, 1],
      [1280, 2],
    ]) {
      await page.setViewportSize({ width, height: 940 });
      await fitWindow(page);
      const overflow = await box.evaluate(async (el, z) => {
        document.documentElement.style.zoom = z;
        el.scrollIntoView({ block: "center", behavior: "instant" });
        await new Promise((done) =>
          requestAnimationFrame(() => requestAnimationFrame(done)),
        );
        return [
          document.documentElement,
          el,
          ...el.querySelectorAll("fieldset, select"),
        ]
          .filter((n) => n.scrollWidth > n.clientWidth + 1)
          .map((n) => [n.tagName, n.scrollWidth, n.clientWidth]);
      }, zoom);
      const name = ["components", label, theme, width, zoom].join("-");
      if (process.env.MAPLE_GRAPH_SHOTS)
        await page.screenshot({
          path: join(process.env.MAPLE_GRAPH_SHOTS, name + ".png"),
        });
      assert.deepEqual(overflow, [], name);
    }
  }
  await page.evaluate(() => (document.documentElement.style.zoom = ""));
  await page.setViewportSize({ width: 1440, height: 940 });
}

const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu"],
});
const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--unified"],
  {
    cwd: new URL("../../../", import.meta.url),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const done = once(lab, "exit");
const failures = [];
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    done.then(() => {
      throw Error("Studio lab exited before startup");
    }),
  ]);
  const [url, key] = JSON.parse(line).author;
  const page = await browser.newPage({
    reducedMotion: "reduce",
    colorScheme: "light",
  });
  page.setDefaultTimeout(8000);
  page.on("pageerror", (e) => failures.push(e.message));
  await page.goto(url);
  await page.getByLabel("Session key").fill(key);
  await page.keyboard.press("Enter");
  await visit(page, "Graph Designer");
  const designer = page.locator("#graph-designer");
  const dialog = designer.getByRole("dialog", { name: "Components and tests" });
  await press(designer, "Components");
  await dialog.getByText(/Save a version before/).waitFor();
  await page.keyboard.press("Escape");
  await dialog.waitFor({ state: "hidden" });
  assert.ok(
    await button(designer, "Components").evaluate((el) => el.matches(":focus")),
  );
  await designer.locator("#save:enabled").press("Enter");
  await designer.getByText("Saved v1").waitFor();
  await page.route("**/api/graph-lifecycle", async (route) => {
    if (route.request().postDataJSON().op !== "component-list")
      return route.continue();
    await dialog.getByText(/Loading v1/).waitFor();
    await route.abort();
    await page.unroute("**/api/graph-lifecycle");
  });
  await press(designer, "Components");
  await press(dialog, "Retry");
  await dialog.getByText("No suite recorded for this version.").waitFor();
  await dialog
    .getByRole("combobox", { name: "Task", exact: true })
    .selectOption("assess_risk");
  await dialog
    .getByRole("combobox", { name: "Component", exact: true })
    .selectOption("fixed");
  await dialog.getByLabel(/Write route/).selectOption("flagged");
  const editor = dialog.getByLabel(/Test cases/);
  await editor.fill("[");
  await press(dialog, "Save and test");
  await dialog.getByText(/Check the test case JSON/).waitFor();
  assert.equal(await editor.inputValue(), "[");
  const suite = (route) =>
    JSON.stringify(
      [{ inputs: { amount: 20 }, expect: { route }, contains: {} }],
      null,
      2,
    );
  await editor.fill(suite("clear"));
  await press(dialog, "Save and test");
  await dialog.getByText(/Case 1 · failed/).waitFor();
  await editor.fill(suite("flagged"));
  await press(dialog, "Save and test");
  await dialog.getByText(/Case 1 · passed/).waitFor();
  await page.keyboard.press("Escape");
  await press(designer, "Components");
  await dialog.getByText(/Case 1 · passed/).waitFor();
  await dialog
    .getByRole("combobox", { name: "Task", exact: true })
    .selectOption("assess_risk");
  assert.equal(await dialog.getByLabel(/Write route/).inputValue(), "flagged");
  assert.equal(await editor.inputValue(), suite("flagged"));
  await reflow(dialog, "bindings");
  assert.deepEqual(failures, []);
  console.log(
    "Graph components passed · saved route, guarded tests, failure and retry, keyboard, themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
