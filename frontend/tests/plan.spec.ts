import { expect, test } from "@playwright/test";

test("a selected intervention plan becomes an isolated community mission", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Tutorial Mode", exact: true }).click();
  await page.getByRole("link", { name: "Pollution Cure Lab" }).click();
  await page.getByRole("link", { name: "Organize this plan" }).click();
  const proposal = page.locator("#proposed-plan");
  await expect(proposal).toContainText("Proposed activities");
  await proposal.getByRole("button", { name: "Create mission" }).click();
  await expect(page.getByText(/Planning estimate ·/)).toBeVisible();
  await expect(page.getByText(/Ground baseline/)).toContainText("Awaiting a subsequent comparable station hour");
});

