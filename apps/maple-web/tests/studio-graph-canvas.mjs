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
  const d = dialog(a);
  const node = (name) => a.locator("#canvas [data-name=" + name + "]");
  const tool = (name) => a.getByRole("button", { name, exact: true }).click();
  assert.equal(await r.locator(".selection-tools").count(), 0);
  assert.ok(await a.locator("#paste-nodes").isDisabled());
  await click(a, "save");
  await a.getByText("Saved v1").waitFor();
  await a.getByLabel("Center on node").selectOption("receive_invoice");
  assert.equal(
    await a.evaluate((host) => host.shadowRoot.activeElement.dataset.name),
    "receive_invoice",
  );
  await a.locator(".graph-overview").click();
  await click(a, "fit");
  await node("issue_payment").press("Enter");
  await node("assess_risk").press("Shift+Enter");
  const group = a.locator("#canvas .flow-node[aria-pressed=true]");
  assert.equal(await group.count(), 2);
  const xs = () =>
    group.evaluateAll((nodes) => nodes.map((n) => parseInt(n.style.left)));
  const before = await xs();
  await node("assess_risk").press("ArrowRight");
  assert.deepEqual(
    await xs(),
    before.map((x) => x + 10),
  );
  const card = await node("assess_risk").boundingBox();
  await author.mouse.move(card.x + 20, card.y + 20);
  await author.mouse.down();
  await author.mouse.move(card.x + 44, card.y + 20, { steps: 3 });
  await author.mouse.up();
  const moved = await xs();
  assert.equal(moved.length, 2);
  assert.ok(moved[0] > before[0] + 10);
  assert.equal(moved[0] - before[0], moved[1] - before[1]);
  await tool("Align left");
  assert.equal(new Set(await xs()).size, 1);
  await tool("Copy");
  await tool("Paste");
  await node("issue_payment_copy1").waitFor();
  await tool("Graph JSON");
  const draft = JSON.parse(await d.locator("textarea").inputValue());
  assert.equal(
    draft.graph.nodes.assess_risk_copy1.routes.clear,
    "issue_payment_copy1",
  );
  assert.ok(draft.effects.includes("issue_payment_copy1"));
  assert.equal(
    draft.policy.rules.filter((rule) => rule.target === "issue_payment_copy1")
      .length,
    2,
  );
  await close(a);
  await click(a, "undo");
  assert.equal(await node("issue_payment_copy1").count(), 0);
  await click(a, "undo");
  await click(a, "undo");
  await click(a, "undo");
  assert.equal(await a.locator("#version").textContent(), "v1");
  await shot("canvas");
  await click(a, "new-graph");
  await d.getByLabel("Graph name").fill("expense_request");
  await act(a, "Create draft");
  await click(a, "save");
  await a.getByText("Saved v2").waitFor();
  await click(a, "versions");
  await act(a, "Compare");
  await d.locator("[data-change=Removed][data-name=issue_payment]").waitFor();
  await d.locator("[data-change=Added][data-name=start]").waitFor();
  await shot("comparison");
  await close(a);
  await click(a, "threads");
  await d.getByLabel("Bind start").selectOption("graph:1");
  await d.getByText("Output · assess_risk").waitFor();
  await act(a, "Start thread");
  await act(a, "Step into");
  await d.locator(".thread-map [data-name=assess_risk]").click();
  await act(a, "Set breakpoint");
  await act(a, "Run");
  await d.getByText(/start\/assess_risk · Breakpoint reached/).waitFor();
  await d.locator(".thread-map .checkpoint-next.has-breakpoint").waitFor();
  await d.getByText("Execution trace").click();
  await shot("debugger");
  await act(a, "Step out");
  await d.getByText(/Waiting for synthetic approval/).waitFor();
  await d.locator(".thread-trace button").first().click();
  await act(a, "Fork checkpoint");
  await d.getByText(/From thread 1/).waitFor();
  await act(a, "Step over");
  await d.getByText(/Waiting for synthetic approval/).waitFor();
  assert.deepEqual(failures, []);
  console.log(
    "Graph canvas passed · multi-select, move, align, guarded paste, undo, overview, pinned diff, nested stepping, breakpoint, trace and fork",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
