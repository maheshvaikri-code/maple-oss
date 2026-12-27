// Keep captures within the compositor viewport. Tall full-page images can
// repeat tiles on macOS. Include the final viewport even for partial pages.
import { join } from "node:path";

export async function captureViews(page, folder, label) {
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
