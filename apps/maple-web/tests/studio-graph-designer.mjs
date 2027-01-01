import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--unified"],
  {
    cwd: new URL("../../../", import.meta.url),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const done = once(lab, "exit");
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu"],
});
const failures = [];
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    done.then(() => {
      throw Error("Lab exited");
    }),
  ]);
  const credentials = JSON.parse(line);
  async function login(role) {
    const [url, key] = credentials[role];
    const page = await browser.newPage({
      reducedMotion: "reduce",
      colorScheme: "light",
    });
    page.setDefaultTimeout(7000);
    page.on("pageerror", (e) => failures.push(e.message));
    await page.goto(url);
    await page.getByLabel("Session key").fill(key);
    await page.keyboard.press("Enter");
    page.setDefaultTimeout(10000);
    await (await studioPage(page, "Graph Designer")).click();
    await page.locator("#graph-designer #runs:enabled").waitFor();
    return page;
  }
  const author = await login("author");
  const reviewer = await login("reviewer");
  const editor = (page) => page.locator("#graph-designer");
  const a = editor(author),
    r = editor(reviewer);
  const click = (box, id) => box.locator("#" + id + ":enabled").press("Enter");
  const dialog = (box) => box.locator("dialog[open]");
  const act = (box, name) =>
    dialog(box).getByRole("button", { name, exact: true }).click();
  const close = async (box) => {
    await act(box, "Close");
    await dialog(box).waitFor({ state: "hidden" });
  };
  const shot = async (label) => {
    for (const theme of ["light", "dark"]) {
      await author.emulateMedia({ colorScheme: theme });
      await author.waitForFunction(
        (t) => document.documentElement.dataset.theme === t,
        theme,
      );
      for (const [width, zoom] of [
        [1440, 1],
        [1280, 1],
        [390, 1],
        [1280, 2],
      ]) {
        await author.setViewportSize({ width, height: 940 });
        await fitWindow(author);
        await author.evaluate(
          (z) => (document.documentElement.style.zoom = z),
          zoom,
        );
        await author.evaluate(
          () =>
            new Promise((res) =>
              requestAnimationFrame(() => requestAnimationFrame(res)),
            ),
        );
        const sizes = await a.evaluate((host) =>
          [
            document.documentElement,
            host,
            host.shadowRoot.querySelector("dialog[open]"),
          ]
            .filter(Boolean)
            .map((n) => [n.scrollWidth, n.clientWidth]),
        );
        for (const [w, v] of sizes)
          assert.ok(w <= v + 1, JSON.stringify({ label, width, zoom, w, v }));
        if (process.env.MAPLE_GRAPH_SHOTS)
          await author.screenshot({
            path:
              process.env.MAPLE_GRAPH_SHOTS +
              "/" +
              label +
              "-" +
              theme +
              "-" +
              width +
              "-" +
              zoom +
              ".png",
          });
      }
    }
    await author.evaluate(() => (document.documentElement.style.zoom = ""));
    await author.setViewportSize({ width: 1440, height: 940 });
  };
  assert.match(await r.locator("#status").innerText(), /No saved versions/);
  assert.equal(await r.locator("#save").isEnabled(), false);
  assert.equal(await a.locator(".flow-node").count(), 6);
  await shot("editor");
  await a.locator("#panel").getByText("Connect to…").click();
  await author.keyboard.press("Escape");
  await a.getByText("Connection cancelled").waitFor();
  assert.equal(
    await a.evaluate((host) => host.shadowRoot.activeElement?.dataset.name),
    "issue_payment",
  );
  assert.equal(await a.locator("#undo").isDisabled(), true);
  await a.locator("#panel").getByText("Connect to…").click();
  await a.locator(".flow-node[data-name=manual_review]").press("Enter");
  await a
    .locator('path[data-edge="issue_payment:manual_review"]')
    .waitFor({ state: "attached" });
  await click(a, "undo");
  assert.equal(
    await a.locator('path[data-edge="issue_payment:manual_review"]').count(),
    0,
  );
  await click(a, "validate");
  await a.getByText("Graph and policy valid").waitFor();
  await click(a, "save");
  await a.getByText("Saved v1").waitFor();
  await click(a, "simulate");
  await act(a, "Run simulation");
  await dialog(a)
    .getByText(/Run 1 · interrupted/)
    .waitFor();
  await act(a, "View path coverage");
  await a.locator("#coverage-map").waitFor();
  assert.ok((await a.locator('path[data-coverage="committed"]').count()) > 0);
  await shot("coverage");
  {
    await act(a, "Next checkpoint");
    const checkpoints = dialog(a).getByLabel("Recorded checkpoint");
    assert.equal(await checkpoints.inputValue(), "0");
    await act(a, "Previous checkpoint");
    assert.equal(await checkpoints.inputValue(), "-1");
  }
  await act(a, "Zoom in");
  await act(a, "Fit");
  await close(a);
  await click(a, "simulate");
  await a.locator("#approve").check();
  await act(a, "Run simulation");
  await dialog(a)
    .getByText(/Run 2 · completed/)
    .waitFor();
  await act(a, "Compare runs");
  await act(a, "Compare coverage");
  await dialog(a).getByText(/First difference at checkpoint/).waitFor();
  await shot("divergence");
  await dialog(a)
    .getByText(/Lost coverage · .*issue_payment/)
    .waitFor();
  await close(a);
  await click(r, "versions");
  await act(r, "Load v1 · Invoice Review");
  await r.locator(".flow-node").first().waitFor();
  assert.equal(await r.locator("#simulate").isEnabled(), false);
  await click(r, "runs");
  await act(r, "Run 1 · v1 · interrupted");
  await act(r, "View path coverage");
  await r.locator("#coverage-map").waitFor();
  await close(r);
  await click(a, "new-graph");
  await dialog(a).getByLabel("Graph name").fill("expense_request");
  await act(a, "Create draft");
  await a.locator(".flow-node[data-name=start]").click();
  await click(a, "compose");
  await a.locator("#compose-insert:enabled").waitFor();
  await shot("compose");
  await click(a, "compose-insert");
  await a.locator('.flow-node[data-name="v1_receive_invoice"]').waitFor();
  assert.equal(await a.locator(".flow-node").count(), 8);
  await click(a, "undo");
  assert.equal(await a.locator(".flow-node").count(), 2);
  await click(a, "redo");
  await click(a, "save");
  await a.getByText("Saved v2").waitFor();
  await click(a, "versions");
  await act(a, "Compare");
  await dialog(a)
    .getByText(/^\d+ changes$/)
    .waitFor();
  await close(a);
  await click(a, "simulate");
  await a.locator("#approve").check();
  await act(a, "Run simulation");
  await dialog(a)
    .getByText(/Run 3 · completed/)
    .waitFor();
  await close(a);
  await a.locator("#graph-picker").selectOption("1");
  await a.getByText("Version loaded").waitFor();
  assert.equal(await a.locator(".flow-node").count(), 6);
  await a.locator("#graph-picker").selectOption("2");
  await a.locator('[data-name="v1_receive_invoice"]').waitFor();
  const endpoint = "**/api/graph-designer";
  let aborted = false;
  const failGet = (route) => {
    if (!aborted && route.request().postDataJSON().op === "get") {
      aborted = true;
      return route.abort();
    }
    return route.continue();
  };
  await author.route(endpoint, failGet);
  await author.locator("#refresh").click();
  await a
    .locator("#status")
    .filter({ hasText: /Could not read/ })
    .waitFor();
  for (const id of ["new-graph", "compose", "graph-picker", "versions", "runs"])
    assert.equal(await a.locator("#" + id).isDisabled(), true, id);
  await author.unroute(endpoint, failGet);
  await click(a, "retry-graph");
  await a.locator("#compose:enabled").waitFor();
  assert.equal(await a.locator("#graph-picker").inputValue(), "2");
  await a.locator("#graph-picker").selectOption("1");
  await a.locator("#version").filter({ hasText: "v1" }).waitFor();
  await click(a, "simulate");
  await dialog(a)
    .getByLabel(/route · string/)
    .selectOption("flagged");
  await shot("fixtures");
  await act(a, "Run simulation");
  await dialog(a)
    .getByText(/Run 4 · completed/)
    .waitFor();
  await act(a, "View path coverage");
  await a
    .locator(
      'path[data-edge="assess_risk:manual_review"][data-coverage=committed]',
    )
    .waitFor({ state: "attached" });
  await close(a);
  let submissions = 0;
  await author.route(endpoint, async (route) => {
    if (route.request().postDataJSON().op !== "simulate")
      return route.continue();
    submissions++;
    await route.fetch();
    await route.abort();
  });
  await click(a, "simulate");
  await act(a, "Run simulation");
  await a
    .getByText(/Outcome unconfirmed/)
    .first()
    .waitFor();
  await close(a);
  await click(a, "versions");
  await close(a);
  await click(a, "simulate");
  await act(a, "Run simulation");
  await a
    .getByText(/^Check Runs/)
    .first()
    .waitFor();
  assert.equal(submissions, 1);
  await close(a);
  await click(a, "runs");
  await act(a, "Run 5 · v1 · interrupted");
  await act(a, "Edit a copy of v1");
  await a.getByText(/Draft from run 5/).waitFor();
  author.once("dialog", (d) => d.dismiss());
  await (await studioPage(author, "Workflows")).click();
  await a.getByText(/Draft from run 5/).waitFor();
  assert.deepEqual(failures, []);
  console.log(
    "Graph Designer passed · visual graph, validation, approval pause, simulation, pinned coverage, reviewer, composition, undo, redo, version diff, checkpoints, lost response, draft protection, themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
