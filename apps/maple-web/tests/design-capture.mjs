// Keep captures within the compositor viewport. Tall full-page images can
// repeat tiles on macOS. Include the final viewport even for partial pages.
import { join } from "node:path";

// A resized macOS Chrome window can reserve toolbar space even headless.
// Pad the native window without changing the emulated viewport or document.
export async function fitWindow(page) {
  if (process.platform !== "darwin") return;
  const session = await page.context().newCDPSession(page);
  try {
    const { windowId, bounds } = await session.send(
      "Browser.getWindowForTarget",
    );
    const height = page.viewportSize().height + 160;
    if (bounds.height < height)
      await session.send("Browser.setWindowBounds", {
        windowId,
        bounds: { height },
      });
  } finally {
    await session.detach();
  }
}

export async function captureViews(page, folder, label) {
  await fitWindow(page);
  const [initial, height, extent] = await page.evaluate(() => [
    scrollY,
    innerHeight,
    document.documentElement.scrollHeight,
  ]);
  try {
    for (let y = 0; y < extent; y += height) {
      await page.evaluate((top) => scrollTo({ top, behavior: "instant" }), y);
      const suffix = y ? "-" + (1 + y / height) : "";
      await page.screenshot({ path: join(folder, label + suffix + ".png") });
    }
  } finally {
    await page.evaluate(
      (top) => scrollTo({ top, behavior: "instant" }),
      initial,
    );
  }
}
