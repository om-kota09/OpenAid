// Takes the README screenshots from a running site (scripts/start.sh) into docs/screenshots/.
// Usage, from apps/web: node scripts/screenshots.mjs [base URL, default http://localhost:3000]
import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const base = process.argv[2] ?? "http://localhost:3000";
const out = resolve(dirname(fileURLToPath(import.meta.url)), "../../../docs/screenshots");
mkdirSync(out, { recursive: true });

// PW_CHANNEL=msedge (or chrome) uses an installed browser instead of Playwright's Chromium.
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL });
const page = await browser.newPage({ viewport: { width: 1280, height: 860 } });
const shot = (name) => page.screenshot({ path: `${out}/${name}.png` });

// Search with a ZIP code: coverage for that county, distances to the nearest office.
await page.goto(`${base}/en`);
await page.getByLabel(/What do you need/i).fill("immigration");
await page.getByLabel(/City or county|ZIP/i).fill("60608");
await page.getByRole("button", { name: "Search" }).click();
await page.getByRole("article").first().waitFor();
await shot("search-results");

// A listing: languages, coverage, fees, and the source each fact came from.
await page.getByRole("article").first().getByRole("link").first().click();
await page.getByRole("heading", { level: 1 }).waitFor();
await page.waitForLoadState("networkidle");
await shot("listing");

// Ask: quoted, cited answers from published listings only.
await page.goto(`${base}/en/ask`);
// Enter sends the question (D-051). Shot from the top, without the focus ring the answer gets.
await page.setViewportSize({ width: 1280, height: 1000 });
await page.getByLabel("Your question").fill("I need help with my green card application in Kane County");
await page.getByLabel("Your question").press("Enter");
await page.getByRole("region", { name: /What the listings say/i }).waitFor({ timeout: 60000 });
await page.evaluate(() => {
  document.activeElement?.blur();
  window.scrollTo(0, 0);
});
await shot("ask");
await page.setViewportSize({ width: 1280, height: 860 });

// Arabic, right to left: an Arabic word finds English listings through the vocabulary table.
await page.goto(`${base}/ar`);
await page.locator("form input").first().fill("محامي");
await page.locator("form input").nth(1).fill("Cook");
await page.locator("form button[type=submit]").click();
await page.getByRole("article").first().waitFor();
await shot("arabic-results");

await browser.close();
console.log(`Saved to ${out}`);
