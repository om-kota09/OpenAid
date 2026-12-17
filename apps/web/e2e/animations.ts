import type { Page } from "@playwright/test";

/**
 * Waits for on-load animations to finish before axe measures colours: the home hero fades in,
 * and axe measuring mid-fade sees blended, too-faint colours. Only finite animations are awaited,
 * since the loading shimmer loops forever.
 */
export async function waitForAnimations(page: Page) {
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((a) => a.effect?.getComputedTiming().iterations !== Infinity)
        .map((a) => a.finished.catch(() => undefined)),
    ),
  );
}
