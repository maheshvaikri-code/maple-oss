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
      if (label === "thread-approval") {
        const paths = await dialog(a)
          .locator(".thread-map path.visited")
          .evaluateAll((edges) =>
            edges.map((edge) => {
              const style = getComputedStyle(edge);
              return [style.strokeWidth, style.stroke, style.vectorEffect];
            }),
          );
        assert.ok(paths.length > 0, "Expected committed child edges");
        const color =
          theme === "light" ? "rgb(9, 101, 67)" : "rgb(118, 228, 178)";
        for (const path of paths)
          assert.deepEqual(path, ["4px", color, "non-scaling-stroke"]);
      }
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
  await click(a, "threads");
  await d.getByText("No threads saved yet.").waitFor();
  await author.keyboard.press("Escape");
  assert.equal(
    await a.evaluate((host) => host.shadowRoot.activeElement.id),
    "threads",
  );
  await click(a, "save");
  await a.getByText("Saved v1").waitFor();
  await click(a, "new-graph");
  await d.getByLabel("Graph name").fill("expense_request");
  await act(a, "Create draft");
  await click(a, "save");
  await a.getByText("Saved v2").waitFor();
  await click(a, "threads");
  await d.getByLabel("Bind start").selectOption("graph:1");
  await d.getByText("Output · assess_risk").waitFor();
  await shot("thread-setup");
  await act(a, "Start thread");
  await d.getByText(/Checkpoint 1 ·/).waitFor();
  await act(a, "Run");
  await act(a, "Pause");
  await d.getByText(/Checkpoint 2 ·/).waitFor();
  await act(a, "Run");
  await d.getByText(/Waiting for synthetic approval/).waitFor();
  await d.getByText(/start\/issue_payment · graph v1/).waitFor();
  await act(a, "View child graph v1");
  await d.locator(".checkpoint-next[data-name=issue_payment]").waitFor();
  await shot("thread-approval");
  await act(a, "View parent graph");
  await d.locator(".checkpoint-next[data-name=start]").waitFor();
  await click(r, "threads");
  await dialog(r)
    .getByText(/^Thread 1 ·/)
    .click();
  await dialog(r)
    .getByText(/Waiting for synthetic approval/)
    .waitFor();
  assert.equal(
    await dialog(r)
      .getByRole("button", { name: /Approve|Step|Run|Fork/ })
      .count(),
    0,
  );
  assert.equal(await dialog(r).locator("pre").count(), 0);
  await close(r);
  await act(a, "Approve and resume");
  await act(a, "Run");
  await d.getByText(/Waiting for synthetic approval/).waitFor();
  await act(a, "Approve and resume");
  await d.getByText(/Thread 1 · v2 · completed/).waitFor();
  await d.getByLabel("Thread checkpoint").selectOption("2");
  await act(a, "Fork checkpoint");
  await d.getByText(/From thread 1/).waitFor();
  await act(a, "View child graph v1");
  await d.locator(".thread-map [data-name=issue_payment]").waitFor();
  await act(a, "View parent graph");
  const endpoint = "**/api/graph-designer";
  await author.route(
    endpoint,
    async (route) => {
      await route.fetch();
      await route.abort();
    },
    { times: 1 },
  );
  await act(a, "Step");
  await d.getByText(/Outcome unconfirmed/).waitFor();
  await act(a, "Refresh threads");
  await d.getByText(/^Thread 2 · .*#2$/).click();
  await d.getByText(/Checkpoint 2 ·/).waitFor();
  await close(a);
  await (await studioPage(author, "Agents")).click();
  const fleet = author.locator("#agent-fleet");
  await fleet.getByRole("button", { name: "New agent", exact: true }).click();
  await fleet.locator("[name=name]").fill("Desk");
  await fleet.locator('[data-fleet-action="create"]').click();
  await fleet.locator("[data-agent-id]").first().waitFor();
  await (await studioPage(author, "Graph Designer")).click();
  await click(a, "threads");
  await d.getByLabel("Bind start").selectOption("agent:0");
  await d.getByLabel("Synthetic topic").fill("warranty");
  await act(a, "Start thread");
  await act(a, "Step");
  await d.getByText(/start · agent v1 ·/).waitFor();
  assert.deepEqual(failures, []);
  console.log(
    "Graph threads passed · keyboard, nested approval, pause, recovery, fork, reviewer, agent, themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
