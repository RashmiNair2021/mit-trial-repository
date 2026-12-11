import { expect, test, type Page } from "@playwright/test";

const PW = "Demo@StartupConnect1";
const DISCLAIMER = "StartupConnect provides preliminary eligibility guidance. The respective funding authority makes the final eligibility and funding decision.";

async function login(page: Page, who: string) {
  await page.goto("/login");
  await page.fill("#email", `${who}@startupconnect.example`);
  await page.fill("#password", PW);
  await page.click("button[type=submit]");
  await page.waitForURL(/dashboard|onboarding/);
}

test("landing search reaches explore with parsed query", async ({ page }) => {
  await page.goto("/");
  await page.fill("#hero-q", "student agritech prototype in Maharashtra");
  await page.click("form[role=search] button");
  await expect(page).toHaveURL(/explore\?q=/);
  await expect(page.getByText("We understood:")).toBeVisible();
});

test("Ananya: dashboard, eligibility, follow-up, save, tracker, ICS", async ({ page }) => {
  await login(page, "ananya.demo");
  await expect(page.getByRole("heading", { name: /Welcome back, Ananya/ })).toBeVisible();
  await expect(page.getByText("Demo Agri-Tech Prototype Grant").first()).toBeVisible();
  await page.getByRole("link", { name: "Demo Agri-Tech Prototype Grant" }).first().click();
  await expect(page.getByText("Your eligibility check")).toBeVisible();
  await expect(page.getByText(DISCLAIMER).first()).toBeVisible();
  await expect(page.getByText(/Missing document/)).toBeVisible();
  await page.getByRole("button", { name: "Generate" }).click();
  await expect(page.getByText(/Submit through the official portal/)).toBeVisible();
  await page.getByLabel("Application status").selectOption("preparing_documents");
  await expect(page.getByText("Tracker updated.")).toBeVisible();
  const dl = page.waitForEvent("download");
  await page.getByRole("button", { name: /Add to calendar/ }).click();
  expect((await dl).suggestedFilename()).toMatch(/\.ics$/);
  await page.goto("/notifications");
  await expect(page.getByText(/Eligibility update: Demo Seed Support Programme/)).toBeVisible();
});

test("Ananya: assistant answers with citations offline", async ({ page }) => {
  await login(page, "ananya.demo");
  await page.goto("/assistant");
  await page.getByRole("button", { name: "New conversation" }).click();
  await page.locator("button.rounded-full", { hasText: "Which opportunities support prototype development?" }).click();
  await expect(page.getByText(/Sources \(\d+\)/)).toBeVisible({ timeout: 20_000 });
});

test("Dr. Meera: faculty recommendations, patent search, eligibility", async ({ page }) => {
  await login(page, "meera.demo");
  await expect(page.getByRole("heading", { name: /Welcome back, Dr\./ })).toBeVisible();
  // Her healthcare prototype matches the faculty research-commercialisation scheme.
  await expect(page.getByText("Demo Research Commercialisation Grant").first()).toBeVisible();
  await page.goto("/explore?q=" + encodeURIComponent("patent support for faculty"));
  await page.getByRole("link", { name: "Demo Faculty Patent Facilitation Scheme" }).first().click();
  await expect(page.getByText("Your eligibility check")).toBeVisible();
  await expect(page.getByText("Potentially Eligible").first()).toBeVisible();
  await expect(page.getByText(DISCLAIMER).first()).toBeVisible();
});

test("compare two opportunities", async ({ page }) => {
  await login(page, "arjun.demo");
  await page.goto("/explore");
  const boxes = page.getByLabel("Compare");
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await page.goto("/compare");
  await expect(page.getByRole("heading", { name: "Side-by-side comparison" })).toBeVisible();
  await expect(page.locator("tbody tr").first()).toBeVisible();
});

test("institution admin sees only aggregated analytics", async ({ page }) => {
  await login(page, "incubation");
  await page.goto("/institution");
  await expect(page.getByText(/Groups smaller than 3 are combined/)).toBeVisible();
});

test("admin: rule tester and review queue", async ({ page }) => {
  await login(page, "admin");
  await page.goto("/admin");
  await page.getByRole("tab", { name: "Rule tester" }).click();
  await page.getByRole("button", { name: "Validate and evaluate" }).click();
  await expect(page.getByText("Your eligibility check")).toBeVisible();
  await page.getByRole("tab", { name: "Review queue" }).click();
  await expect(page.getByRole("combobox", { name: "Queue status" })).toBeVisible();
});

test("regular user cannot open admin", async ({ page }) => {
  await login(page, "meera.demo");
  await page.goto("/admin");
  await expect(page.getByText(/do not have access/i)).toBeVisible();
});
