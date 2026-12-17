import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { waitForAnimations } from "./animations";

async function expectAccessible(page: Page) {
  await expect(page).toHaveTitle(/\S/);
  await expect(page.locator("[aria-busy='true']")).toHaveCount(0);
  await waitForAnimations(page);
  const results = await new AxeBuilder({ page: page as never }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`)).toEqual([]);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
}

test("A11: a Spanish question gets quoted, cited answers with next steps", async ({ page }) => {
  await page.goto("/es/ask");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Haga una pregunta");
  await expectAccessible(page);

  await page.getByLabel("Su pregunta").fill("necesito un abogado de inmigración");
  await page.getByRole("button", { name: "Preguntar" }).click();

  const answer = page.getByRole("region", { name: "Lo que dicen los servicios" });
  await expect(answer).toBeVisible();
  const first = answer.getByRole("figure").first();
  await expect(first.locator("blockquote")).not.toBeEmpty();
  await expect(first.getByRole("link", { name: "Ver servicio" })).toHaveAttribute("href", /^\/es\/resources\//);
  await expect(page.getByRole("heading", { name: "Próximos pasos" })).toBeVisible();
  // The question never reaches the URL.
  expect(page.url()).not.toContain("abogado");
  await expectAccessible(page);

  await first.getByRole("link", { name: "Ver servicio" }).click();
  await expect(page).toHaveURL(/\/es\/resources\/[a-z0-9-]+$/);
});

test("A12: a ZIP code asks for the county, and picking one answers", async ({ page }) => {
  await page.goto("/en/ask");
  await page.getByLabel("Your question").fill("English classes near 60505");
  await page.getByRole("button", { name: "Ask", exact: true }).click();

  const clarify = page.getByRole("region", { name: /Which county/ });
  await expect(clarify).toBeVisible();
  await expectAccessible(page);
  await clarify.getByRole("button", { name: "Kane County" }).click();
  await expect(page.getByLabel("County (optional)")).toHaveValue("IL-kane");
  await expect(page.getByRole("region", { name: "What the listings say" })).toBeVisible();
});

test("A13: an off-topic question says so instead of guessing", async ({ page }) => {
  await page.goto("/en/ask");
  await page.getByLabel("Your question").fill("how do I fix my car transmission");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByRole("heading", { name: /couldn.t find a listing/ })).toBeVisible();
  await expect(page.getByRole("region", { name: "What the listings say" })).toHaveCount(0);
  await expectAccessible(page);
});

test("a vague question asks what kind of help, linking to the directory", async ({ page }) => {
  await page.goto("/en/ask");
  await page.getByLabel("Your question").fill("help");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  const clarify = page.getByRole("region", { name: /What kind of help/ });
  await expect(clarify).toBeVisible();
  await expect(clarify.getByRole("link").first()).toHaveAttribute("href", /\/en\/resources\?category=/);
});

test("Arabic page lays out right to left and stays accessible", async ({ page }) => {
  await page.goto("/ar/ask");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expectAccessible(page);
});

test("Arabic suggestions are in Arabic and the county in them is used", async ({ page }) => {
  await page.goto("/ar/ask");
  await page.getByRole("button", { name: "أبحث عن عمل في مقاطعة كين" }).click();
  await expect(page.getByRole("heading", { name: "ما تقوله الخدمات المنشورة" })).toBeVisible();
  await expect(page.getByText("Employment coaching").first()).toBeVisible();
});
