import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { waitForAnimations } from "./animations";

async function expectNoSeriousAxeViolations(page: Page) {
  // Next.js streams metadata, so the <title> can land a moment after a client navigation.
  await expect(page).toHaveTitle(/\S/);
  await expect(page.locator("[aria-busy='true']")).toHaveCount(0);
  await waitForAnimations(page);
  // axe bundles its own playwright-core types, hence the cast.
  const results = await new AxeBuilder({ page: page as never }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`)).toEqual([]);
}

/** Desktop shows a sidebar; narrow screens need the filter drawer opened first. */
async function openFilters(page: Page) {
  const toggle = page.getByRole("button", { name: /Show filters|Mostrar filtros/ });
  const sidebar = page.getByRole("complementary");
  // On a direct page load the server renders the filters before React hydrates them, so for a moment
  // they are on screen but inert: the phone toggle does not open the drawer yet. Results are fetched only
  // once hydrated, so wait for the count ("3 services"). After a client-side navigation the page is
  // already live and this passes at once.
  await expect(page.locator("#results-heading")).toHaveText(/\d/);
  if (await toggle.isVisible()) {
    await toggle.click();
    return page.locator("[id$='-drawer']");
  }
  return sidebar;
}

async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
}

test("north star: Spanish speaker in Aurora finds legal aid and its source", async ({ page }) => {
  await page.goto("/es");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/Encuentre apoyo local/);
  await expectNoSeriousAxeViolations(page);
  await expectNoHorizontalScroll(page);

  await page.getByLabel("Ciudad o condado").fill("Aurora");
  await page.getByRole("button", { name: "Buscar" }).click();
  await expect(page).toHaveURL(/\/es\/resources\?area=Aurora/);

  // Aurora spans several counties: OpenAid asks instead of guessing.
  const notice = page.getByRole("status").filter({ hasText: "más de un condado" });
  await expect(notice).toBeVisible();
  await notice.getByRole("button", { name: "Condado de Kane" }).click();
  await expect(page).toHaveURL(/area=IL-kane/);

  await page.getByRole("group", { name: "Tema" }).getByLabel("Ayuda legal").check();
  const filters = await openFilters(page);
  await filters.getByLabel("Español").check();
  await expect(page).toHaveURL(/category=legal/);
  await expect(page).toHaveURL(/lang=es/);

  const card = page.getByRole("article").filter({ hasText: "Immigration legal consultations" });
  await expect(card).toBeVisible();
  await expect(card).toContainText("Atiende el condado de Kane");
  await expect(card).toContainText("El proveedor indica Español");
  await expectNoSeriousAxeViolations(page);
  await expectNoHorizontalScroll(page);

  await card.getByRole("link", { name: "Immigration legal consultations" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Immigration legal consultations");
  await expect(page.getByText("comparada con la fuente publicada por el proveedor")).toBeVisible();
  await expect(page.getByRole("link", { name: "Abrir la fuente original" })).toHaveAttribute("href", /^https:\/\//);
  await expect(page.getByRole("link", { name: /Llamar al/ }).first()).toHaveAttribute("href", /^tel:/);
  await expectNoSeriousAxeViolations(page);
  await expectNoHorizontalScroll(page);
});

test("A03: missing details are shown as unknown, never as free", async ({ page }) => {
  await page.goto("/en/resources/harbor-citizenship-workshops");
  await expect(page.getByText("Fee information unavailable").first()).toBeVisible();
  await expect(page.getByText("has not listed which languages")).toBeVisible();
  await expect(page.getByText(/^Free$/)).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);
});

test("A04: office in Kane County but serving only Cook is not a Kane result", async ({ page }) => {
  await page.goto("/en/resources?area=IL-kane&category=legal,employment");
  await expect(page.getByRole("heading", { name: /services?$/ })).toBeVisible();
  await expect(page.getByRole("article").filter({ hasText: "Workers' rights legal clinic" })).toHaveCount(0);
  await page.goto("/en/resources?area=IL-cook&category=legal,employment");
  await expect(page.getByRole("article").filter({ hasText: "Workers' rights legal clinic" })).toBeVisible();
});

test("A05: a slow older search cannot overwrite newer results", async ({ page }) => {
  await page.route("**/api/v1/resources/search", async (route) => {
    const body = route.request().postDataJSON() as { categories?: string[] };
    if (body.categories?.includes("health")) await new Promise((r) => setTimeout(r, 1500));
    try {
      await route.continue();
    } catch {
      /* the page aborted this request, as intended */
    }
  });
  await page.goto("/en/resources");
  await expect(page.getByRole("article").first()).toBeVisible();
  const topics = page.getByRole("group", { name: "Topic" });
  await topics.getByLabel("Health care navigation").check(); // slow request starts
  await topics.getByLabel("Health care navigation").uncheck();
  await topics.getByLabel("English classes").check(); // newest request is fast
  await page.waitForTimeout(2500); // let the slow response arrive
  await expect(page).toHaveURL(/category=language_learning$/);
  const titles = await page.getByRole("article").locator("h3").allTextContents();
  expect(titles.length).toBeGreaterThan(0);
  for (const title of titles) expect(title).toMatch(/English|ESL/);
});

test("empty results offer one-click relaxation that keeps other filters", async ({ page }) => {
  await page.goto("/en/resources?category=health&area=IL-kane&lang=ar");
  await expect(page.getByText("No services match all of your filters")).toBeVisible();
  await page.getByRole("button", { name: /Remove language filter/ }).click();
  await expect(page).toHaveURL(/category=health/);
  await expect(page).toHaveURL(/area=IL-kane/);
  await expect(page).not.toHaveURL(/lang=/);
  await expect(page.getByRole("article").first()).toBeVisible();
});

test("a ZIP code outside Illinois asks for a county instead of guessing", async ({ page }) => {
  await page.goto("/en/resources?area=90210");
  const alert = page.getByRole("alert").filter({ hasText: "We don't recognize that ZIP code in Illinois" });
  await expect(alert).toBeVisible();
  await alert.getByRole("button", { name: "DuPage County" }).click();
  await expect(page).toHaveURL(/area=IL-dupage/);
});

test("search words are not put in the URL", async ({ page }) => {
  await page.goto("/en");
  await page.getByLabel("What do you need help with?").fill("abogado");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.getByRole("article").first()).toBeVisible();
  expect(page.url()).not.toContain("abogado");
});

test("keyboard: skip link is the first focusable element", async ({ page }) => {
  await page.goto("/en");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to main content" });
  await expect(skip).toBeFocused();
  // Quick exit comes next, wherever the layout shows it.
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Quick exit" })).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main")).toBeFocused();
});

test("archived services return a bilingual not-found page", async ({ page }) => {
  const res = await page.goto("/en/resources/willow-closed-program");
  expect(res?.status()).toBe(404);
  await expect(page.getByText("This service isn't available")).toBeVisible();
});

test("navigator turns answers into directory filters without asking about status", async ({ page }) => {
  await page.goto("/en/get-help");
  await expect(page.getByText(/never ask about immigration status/)).toBeVisible();
  await page.getByLabel("Legal help").check();
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await page.getByRole("button", { name: "Kane County" }).click();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByLabel("Spanish").check();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("button", { name: "Skip" }).click(); // mode
  await page.getByLabel("Yes").check();
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByRole("heading", { name: "Check your answers" })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await page.getByRole("button", { name: "Show matching services" }).click();
  await expect(page).toHaveURL(/category=legal&area=IL-kane&lang=es&fee=free%2Csliding_scale/);
  await expect(page.getByRole("article").filter({ hasText: "Immigration legal consultations" })).toBeVisible();
});

test("guest plan: add, check off, survive reload, warn on changes, clear", async ({ page }) => {
  await page.goto("/en/resources/riverbend-immigration-consultations");
  await page.getByRole("button", { name: "Add to my plan" }).locator("visible=true").click();
  await expect(page.getByText("Added to your plan").locator("visible=true")).toBeVisible();
  await page.goto("/en/plan");
  await expect(page.getByText(/kept only in this browser tab/)).toBeVisible();
  const card = page.getByRole("article").filter({ hasText: "Immigration legal consultations" });
  await expect(card.getByText("Any immigration notices you have received")).toBeVisible();
  await expect(card.getByText(/Suggestion, not a provider requirement/)).toBeVisible();
  const firstStep = card.getByRole("checkbox").first();
  await firstStep.check();
  await page.reload();
  await expect(page.getByRole("article").getByRole("checkbox").first()).toBeChecked();
  await expect(page.getByText("1 of 5 steps done")).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  // Simulate a listing that changed after it was saved, and one that was withdrawn.
  await page.evaluate(() => {
    const plan = JSON.parse(sessionStorage.getItem("openaid:plan")!);
    plan.items[0].version = 0;
    plan.items.push({
      ...plan.items[0],
      slug: "willow-closed-program",
      name: "Former walk-in legal clinic",
      version: 1,
    });
    sessionStorage.setItem("openaid:plan", JSON.stringify(plan));
  });
  await page.reload();
  await expect(page.getByText(/information changed after you added it/)).toBeVisible();
  await expect(page.getByText(/no longer listed/)).toBeVisible();

  await page.getByRole("button", { name: "Clear this session" }).click();
  const dialog = page.getByRole("dialog", { name: "Clear your plan?" });
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: "Clear plan" }).click();
  await expect(page.getByText("Your plan was cleared.")).toBeVisible();
  await expect(page.getByText(/Your plan is empty/)).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("openaid:plan"))).toBeNull();
});

test("Arabic preview renders right-to-left with a preview notice and isolated provider text", async ({ page }) => {
  await page.goto("/ar/resources/riverbend-immigration-consultations");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("html")).toHaveAttribute("lang", "ar");
  await expect(page.getByText(/ترجمة أولية لم يراجعها مترجمون محترفون/)).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveAttribute("dir", "auto");
  await expect(page.getByText("الإنجليزية والإسبانية").first()).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await expectNoHorizontalScroll(page);
  await page.goto("/fr");
  await expect(page.getByText(/Version française en aperçu/)).toBeVisible();
});

test("a county picked from the URL shows its name, and re-submitting keeps it", async ({ page }) => {
  await page.goto("/en/resources?area=IL-kane&category=legal");
  const filters = await openFilters(page);
  const box = filters.getByLabel("City or county");
  await expect(box).toHaveValue("Kane County");
  await filters.getByRole("button", { name: "Update area" }).click();
  await expect(page).toHaveURL(/area=IL-kane/);
  await expect(page.getByRole("article").first()).toContainText("Kane County");
});

test("before the page's script runs, the filter forms keep the filters", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop", "the phone filter drawer cannot open without the page's script");
  // Block the app's scripts: the server-rendered page stays on screen but React never hydrates it,
  // so each submit is the browser's own form submission.
  await page.route("**/_next/static/chunks/**", (route) => route.abort());
  await page.goto("/en/resources?area=IL-kane&category=legal&lang=es");
  const sidebar = page.getByRole("complementary");
  const box = sidebar.getByLabel("City or county");
  await expect(box).toHaveValue("Kane County");

  await box.fill("Aurora");
  await sidebar.getByRole("button", { name: "Update area" }).click();
  await expect(page).toHaveURL(/area=Aurora/);
  expect(new URL(page.url()).searchParams.get("category")).toBe("legal");
  expect(new URL(page.url()).searchParams.get("lang")).toBe("es");

  // The search form keeps the filters too, and never puts the search words in the URL (D-008).
  await page.getByRole("searchbox", { name: "Search services" }).fill("lawyer");
  const reloaded = page.waitForEvent("framenavigated");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await reloaded;
  const params = new URL(page.url()).searchParams;
  expect([params.get("area"), params.get("category"), params.get("lang")]).toEqual(["Aurora", "legal", "es"]);
  expect(page.url()).not.toContain("lawyer");
});

test("French and Arabic searches find English-language records", async ({ page }) => {
  await page.goto("/fr");
  await page.getByLabel("De quelle aide avez-vous besoin ?").fill("avocat");
  await page.getByRole("button", { name: "Rechercher" }).click();
  await expect(page.getByRole("article").filter({ hasText: "Immigration legal consultations" })).toBeVisible();

  await page.goto("/ar");
  await page.getByLabel("ما نوع المساعدة التي تحتاجها؟").fill("دروس اللغة الإنجليزية");
  await page.getByRole("button", { name: "بحث", exact: true }).click();
  await expect(page.getByRole("article").filter({ hasText: "English classes for adults" })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
});

test("county names typed in Spanish or Arabic are understood", async ({ page }) => {
  await page.goto("/es");
  await page.getByLabel("Ciudad o condado").fill("Condado de Kane");
  await page.getByRole("button", { name: "Buscar" }).click();
  await expect(page.getByRole("article").filter({ hasText: "Immigration legal consultations" })).toBeVisible();
  await expect(page.getByText("No reconocemos ese lugar")).toHaveCount(0);

  await page.goto("/ar");
  await page.getByLabel("المدينة أو المقاطعة").fill("مقاطعة كين");
  await page.getByRole("button", { name: "بحث", exact: true }).click();
  await expect(page.getByRole("article").filter({ hasText: "Immigration legal consultations" })).toBeVisible();
  await expect(page.getByText("لم نتعرف على هذا المكان")).toHaveCount(0);
});

test("a misspelled search shows results for the corrected words and says so", async ({ page }) => {
  await page.goto("/en");
  await page.getByLabel("What do you need help with?").fill("imigration lawer");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.getByText("these are results for “immigration lawyer”")).toBeVisible();
  await expect(page.getByRole("article").filter({ hasText: "Immigration legal consultations" })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
});

// One transparent pixel stands in for map tiles, so tests never call the tile server.
const PIXEL = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);

test("ZIP search: nearest offices first, distances, and an opt-in map", async ({ page }) => {
  const tileRequests: string[] = [];
  await page.route("https://tile.openstreetmap.org/**", (route) => {
    tileRequests.push(route.request().url());
    return route.fulfill({ contentType: "image/png", body: PIXEL });
  });
  // 60123 is in Elgin, Kane County.
  await page.goto("/en/resources?area=60123");
  const sort = page.getByLabel("Sort by");
  await expect(sort).toHaveValue("relevance");
  await sort.selectOption("nearest");
  await expect(page).toHaveURL(/sort=nearest/);

  const first = page.getByRole("article").first();
  await expect(first).toContainText(/About \d+(\.\d)? mi to the nearest office/);
  // The closest offices (in Elgin) belong to services that do not cover Kane County: not shown.
  await expect(page.getByRole("article").filter({ hasText: "Workers' rights legal clinic" })).toHaveCount(0);

  expect(tileRequests).toEqual([]); // nothing loads from the tile server until asked
  await page.getByRole("button", { name: "Show offices on a map" }).click();
  const map = page.getByRole("img", { name: /Map of \d+ offices?/ });
  await expect(map).toBeVisible();
  await expect(page.getByRole("link", { name: /OpenStreetMap contributors/ })).toBeVisible();
  await expect(page.getByText("An office nearby does not mean the service covers your area.")).toBeVisible();
  expect(tileRequests.length).toBeGreaterThan(0);
  await expectNoSeriousAxeViolations(page);
  await expectNoHorizontalScroll(page);

  await page.getByRole("button", { name: "Hide map" }).click();
  await expect(map).toHaveCount(0);
});

test("a town search can also sort by nearest office; a county search cannot", async ({ page }) => {
  await page.goto("/fr/resources?area=Geneva");
  const sort = page.getByLabel("Trier par");
  await sort.selectOption("nearest");
  await expect(page).toHaveURL(/sort=nearest/);
  await expect(page.getByRole("article").first()).toContainText("du bureau le plus proche");
  await page.goto("/fr/resources?area=IL-kane");
  await expect(page.getByRole("heading", { level: 2, name: /service/ })).toBeVisible();
  await expect(page.getByLabel("Trier par")).toHaveCount(0);
});

test("a ZIP code typed with the search words is used as the area", async ({ page }) => {
  await page.goto("/en/resources");
  await page.getByRole("searchbox").fill("legal help near 60505");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("Showing services for ZIP code 60505, taken from your search words.")).toBeVisible();
  await expect(page.getByRole("article").filter({ hasText: "Immigration legal consultations" })).toBeVisible();
  // Will County only: not shown for an Aurora ZIP.
  await expect(page.getByRole("article").filter({ hasText: "Immigration legal services" })).toHaveCount(0);
  await expect(page).not.toHaveURL(/60505/); // search words stay out of the URL
  await expectNoSeriousAxeViolations(page);
});

test("detail page: office map in Spanish, loaded only on request", async ({ page }) => {
  await page.route("https://tile.openstreetmap.org/**", (route) =>
    route.fulfill({ contentType: "image/png", body: PIXEL }),
  );
  await page.goto("/es/resources/riverbend-immigration-consultations");
  await page.getByRole("button", { name: "Ver las oficinas en un mapa" }).click();
  await expect(page.getByRole("img", { name: "Mapa de 1 oficina" })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await expectNoHorizontalScroll(page);
});

test("about, privacy and terms pages are linked from every page footer", async ({ page }) => {
  for (const [locale, footerLabel, heading] of [
    ["en", "Privacy", "Privacy"],
    ["ar", "الخصوصية", "الخصوصية"],
  ] as const) {
    await page.goto(`/${locale}`);
    await page.getByRole("contentinfo").getByRole("link", { name: footerLabel, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`/${locale}/privacy$`));
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
    await expectNoSeriousAxeViolations(page);
    await expectNoHorizontalScroll(page);
  }
  for (const path of ["/en/about", "/en/terms", "/es/privacy", "/fr/terms"]) {
    const response = await page.goto(path);
    expect(response?.status()).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  }
});

test("quick exit: leaves at once, clears this tab, and Back skips the page it left", async ({ page }) => {
  // Stand in for the weather page, so the test needs no outside network.
  await page.route("https://www.google.com/**", (route) =>
    route.fulfill({ status: 200, contentType: "text/html", body: "<title>Weather</title><p>Weather</p>" }),
  );
  await page.goto("/en");
  await page.getByLabel(/What do you need/i).fill("food");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL(/\/en\/resources/);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Ask" }).click();
  await expect(page).toHaveURL(/\/en\/ask$/);
  expect(await page.evaluate(() => sessionStorage.length)).toBeGreaterThan(0);

  await page.getByRole("button", { name: "Quick exit" }).click();
  await expect(page).toHaveURL("https://www.google.com/search?q=weather");

  // The Ask page was replaced in history, and the tab no longer holds the search words.
  await page.goBack();
  await expect(page).toHaveURL(/\/en\/resources/);
  expect(await page.evaluate(() => sessionStorage.length)).toBe(0);
});

test("tablet widths: header controls stay on screen and nothing scrolls sideways", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "mobile", "sets its own widths");
  const exit = /^(Quick exit|Salida rápida|Sortie rapide|خروج سريع)$/;
  for (const width of [768, 900, 1024, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const locale of ["en", "es", "fr", "ar"]) {
      await page.goto(`/${locale}`);
      await expectNoHorizontalScroll(page);
      await expect(page.locator("header button[aria-controls]"), `${locale} at ${width}px`).toBeInViewport({
        ratio: 1,
      });
      await expect(page.getByRole("button", { name: exit }), `${locale} at ${width}px`).toBeInViewport({ ratio: 1 });
    }
  }
});
