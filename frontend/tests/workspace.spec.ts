import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
async function tutorial(page: Page) {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Tutorial Mode", exact: true })
    .click();
  await expect(
    page.getByText("SIMULATION MODE — NOT LIVE ENVIRONMENTAL DATA"),
  ).toBeVisible();
  await expect(page.getByLabel("Scenario preset")).toBeEnabled();
}
test("live location, navigation and mobile layout", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Environmental briefing" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "New Delhi" }).click();
  await page.getByLabel("Reference city").selectOption("Pune");
  await expect(page.getByRole("button", { name: "Pune" })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page
    .getByRole("link", { name: "Truth Inspector", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Truth Inspector", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
});
test("duplicate provenance and source removal", async ({ page }) => {
  await tutorial(page);
  await page.getByLabel("Scenario preset").selectOption("conflict");
  await page.getByRole("button", { name: "Run analysis" }).click();
  await expect(
    page.getByText("Republished station", { exact: true }).first(),
  ).toBeVisible();
  await expect(page.locator(".lab-value")).toContainText("89");
  await page.getByLabel("Monitor B", { exact: true }).uncheck();
  await page.getByLabel("Monitor C", { exact: true }).uncheck();
  await expect(page.locator(".lab-value")).toContainText("67");
  await page.getByRole("button", { name: "Exit Tutorial" }).click();
  await expect(
    page.getByRole("heading", { name: "Environmental briefing" }),
  ).toBeVisible();
});
test("budget changes recompute the plan", async ({ page }) => {
  await tutorial(page);
  await page.getByRole("link", { name: "Pollution Cure Lab" }).click();
  await expect(
    page.getByRole("heading", { name: /kg potential avoided/ }),
  ).toBeVisible();
  await page.getByRole("slider", { name: "Available budget" }).focus();
  await page.keyboard.press("Home");
  await expect(
    page.getByText("No enabled implementation level fits these constraints."),
  ).toBeVisible();
});
test("offline tutorial and independent operational review", async ({
  page,
}) => {
  await page.route(/^https:\/\//, (route) => route.abort());
  await tutorial(page);
  await page.getByRole("link", { name: "Community Actions" }).click();
  await page.getByRole("button", { name: "Create mission" }).first().click();
  await page.getByRole("button", { name: "Join mission" }).click();
  await expect(page.getByText(/1 registered participant/)).toBeVisible();
  await page.getByText("Operational verification", { exact: true }).click();
  await page.getByLabel("Document reference").fill("Synthetic record 17");
  await page
    .getByLabel("Documented outcome")
    .fill("Simulated agency review completed");
  await page.getByRole("button", { name: "Submit record" }).click();
  await page
    .getByRole("button", { name: "Simulate independent review" })
    .click();
  await expect(page.getByText(/completed · 1 registered/)).toBeVisible();
});
