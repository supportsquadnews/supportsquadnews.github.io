import { test, expect, type Page } from "@playwright/test";
const day = 86400000;
async function open(page: Page) {
  await page.route("**/news.json", async (route) => {
    const now = Date.now();
    const articles = [
      "hardware",
      "security",
      "ai",
      "dev",
      "tech",
      "data",
      "dev",
    ].map((category, i) => {
      const pub = now - (i === 6 ? 8 : 1) * day;
      return {
        id: String(i),
        category,
        title_en: "Test fixture " + i,
        title_ar: "اختبار العنوان " + i,
        summary_en: "Synthetic summary",
        summary_ar: "ملخص تجريبي",
        source: "Kubernetes",
        source_url: "https://kubernetes.io/blog/test" + i,
        author: "",
        license: "by",
        translation: "machine",
        published_at: new Date(pub).toISOString(),
        expires_at: new Date(pub + day * 7).toISOString(),
      };
    });
    await route.fulfill({
      json: { articles, updated_at: new Date(now).toISOString() },
    });
  });
  await page.goto("/");
  await expect(page.locator("article")).toHaveCount(6);
}
for (const [locale, dir, width] of [
  ["ar-SA", "rtl", 360],
  ["en-US", "ltr", 1366],
  ["fr-FR", "ltr", 768],
  ["ar-EG", "rtl", 1280],
  ["en-GB", "ltr", 320],
] as const) {
  test(locale + " at " + width, async ({ browser }) => {
    const page = await browser.newPage({
      locale,
      viewport: { width, height: 850 },
      colorScheme: "dark",
    });
    await open(page);
    await expect(page.locator("html")).toHaveAttribute("dir", dir);
    await expect(page.locator(".brand img")).toHaveAttribute(
      "src",
      "./dark.png",
    );
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    const box = await page.locator(".card").first().boundingBox();
    if (width <= 360) expect(box!.width).toBeGreaterThan(width * 0.85);
    await page.locator(".slides .icon").last().click();
    await expect(page.locator("h1 a")).toHaveAttribute("href", /test2$/);
    await page.emulateMedia({ colorScheme: "light" });
    await expect(page.locator(".brand img")).toHaveAttribute(
      "src",
      "./light.png",
    );
    await page.close();
  });
}
test("preferences, bookmarks, categories and search", async ({ page }) => {
  await open(page);
  await page.getByLabel("Theme", { exact: true }).click();
  await page.getByText("Dark", { exact: true }).click();
  await page.locator(".hero .mark").click();
  await page.locator(".lang").click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.locator(".lang").click();
  await page.getByLabel("Saved stories").click();
  await expect(page.locator(".card")).toHaveCount(1);
  await page.getByLabel("Saved stories").click();
  await page.locator("nav").getByText("Programming").click();
  await expect(page.locator(".card")).toHaveCount(1);
  await page.locator("nav").getByText("All News").click();
  await page.getByRole("searchbox").fill("fixture 2");
  await expect(page.locator("h3")).toHaveText("Test fixture 2");
  await page.getByRole("searchbox").fill("fixture 6");
  await expect(page.locator("article")).toHaveCount(0);
});
test("expiry removes stories in an open tab", async ({ page }) => {
  await page.clock.install();
  await open(page);
  await page.unroute("**/news.json");
  await page.route("**/news.json", (r) => r.abort());
  await page.clock.fastForward(7 * day);
  await expect(page.locator("article")).toHaveCount(0);
});
