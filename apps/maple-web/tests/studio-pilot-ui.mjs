// Read-only checks run after the real decisions have been reconciled.
import assert from "node:assert/strict";
import { join } from "node:path";

async function layouts(page, name) {
  const panel = page.locator("#workbench .panel").last();
  for (const colorScheme of ["light", "dark"]) {
    await page.emulateMedia({colorScheme, reducedMotion:"reduce"});
    await page.waitForFunction(t => document.documentElement.dataset.theme === t, colorScheme);
    for (const [width, zoom] of [[1440,1],[1280,1],[1280,2],[360,1]]) {
      await page.setViewportSize({width,height:1000});
      await page.evaluate(z => document.documentElement.style.zoom = z, zoom);
      await panel.scrollIntoViewIfNeeded();
      assert.ok(await panel.evaluate(el => {
        if (!matchMedia("(prefers-reduced-motion: reduce)").matches ||
            document.documentElement.scrollWidth > innerWidth + 1) return false;
        return [...el.querySelectorAll("select, button, .bench-line, pre")].every(node =>
          node.scrollWidth <= node.clientWidth + 1);
      }));
      if (name === "queue") {
        const positions = await panel.locator(".bench-line button").evaluateAll(
          buttons => buttons.map(b => Math.round(b.getBoundingClientRect().left)));
        assert.equal(positions.length, 3);
        assert.equal(new Set(positions).size, 1);
      }
      if (process.env.MAPLE_STUDIO_SHOTS)
        await panel.screenshot({path:join(process.env.MAPLE_STUDIO_SHOTS,
          [name,colorScheme,width,zoom].join("-")+".png")});
    }
    const contrast = await panel.locator(".chip").evaluateAll(chips => {
      const light = color => {
        const [r,g,b] = color.match(/\d+/g).map(x => +x/255)
          .map(v => v <= .04045 ? v/12.92 : ((v+.055)/1.055)**2.4);
        return .2126*r+.7152*g+.0722*b;
      };
      return chips.map(el => {
        const style = getComputedStyle(el);
        const fg = light(style.color), bg = light(style.backgroundColor);
        return (Math.max(fg,bg)+.05)/(Math.min(fg,bg)+.05);
      });
    });
    assert.ok(contrast.length && Math.min(...contrast) >= 4.5);
    console.log(name, colorScheme, "minimum badge contrast", Math.min(...contrast).toFixed(2));
  }
  await page.evaluate(() => document.documentElement.style.zoom = 1);
  await page.setViewportSize({width:1280,height:960});
}

export async function verifyUI(page, rows) {
  const button = name => page.getByRole("button", { name, exact:true });
  const filter = page.getByRole("combobox", { name:"Decision status" });
  const refresh = button("Refresh queue");
  const inspect = button("Inspect ticket 3.0");
  const back = button("Back to queue");
  const text = pattern => page.getByText(pattern).first().waitFor();
  const focused = async control => assert.ok(await control.evaluate(el => el === document.activeElement));
  await text(/Showing 3 of 3/);
  await layouts(page, "queue");
  await filter.focus();
  await page.keyboard.press("p");
  await text(/No matching submissions/);
  await focused(filter);
  console.log("Pilot keyboard filter passed.");
  assert.equal(await filter.inputValue(), "pending");
  for (const row of rows) {
    await filter.selectOption(row.state);
    await text(/Showing 1 of 3/);
    assert.equal(await page.getByRole("button", { name:/^Inspect ticket/ }).count(), 1);
    await button("Inspect ticket " + row.version).waitFor();
  }
  await filter.selectOption("approved");
  await refresh.press("Enter");
  await inspect.waitFor();
  assert.equal(await filter.inputValue(), "approved");
  await filter.focus();
  await page.keyboard.press("Tab");
  await focused(inspect);
  await page.keyboard.press("Enter");
  await text(/classify → review/);
  await focused(page.getByRole("heading", {name:"Proposal details"}));
  await page.keyboard.press("Tab");
  await focused(back);
  await page.keyboard.press("Enter");
  await inspect.waitFor();
  await focused(inspect);
  assert.equal(await filter.inputValue(), "approved");
  await filter.selectOption("all");
  console.log("Pilot focus return passed.");

  // Delay a read, fail it, then recover from the real server.
  const endpoint = new URL("/api/submissions", page.url()).href;
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  await page.route(endpoint, async route => {
    await gate;
    await route.fulfill({status:503});
  }, {times:1});
  try {
    await refresh.press("Enter");
    await text(/Reading proposals/);
  } finally {
    release();
  }
  await text(/Queue unavailable/);
  await refresh.press("Enter");
  await inspect.waitFor();
  const fixture = json => page.route(endpoint, route => route.fulfill({json}), {times:1});
  await fixture({items:[]});
  await refresh.press("Enter");
  await text(/No submissions/);
  console.log("Pilot failed and empty reads passed.");
  await refresh.press("Enter");
  await inspect.waitFor();

  // These hypothetical responses never change any server records.
  const {name, version, policy, submitted, sha256} = rows.find(r => r.version === "3.0");
  for (const state of ["pending", "unresolved"]) {
    const item = {name, version, policy, submitted, sha256, state, execution:"none"};
    await fixture({items:[item]});
    await refresh.press("Enter");
    await text(/Showing 1 of 1/);
    await fixture({...item, text:"{}", stale:state === "pending"});
    await inspect.press("Enter");
    await text(state === "pending" ? /Policy changed/ : /Do not retry/);
    assert.equal(await page.getByLabel("Review key").count(),0);
    for (const action of ["Approve", "Reject", "Withdraw"])
      assert.equal(await button(action + " proposal").count(),0);
    assert.equal(await page.getByText(/Invalid Date/).count(),0);
    if (state === "unresolved") await layouts(page, "unresolved");
    await back.press("Enter");
    await text(/Showing 3 of 3/);
  }
}
