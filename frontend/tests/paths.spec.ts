import { expect, test } from "@playwright/test";
test("forecast path changes after a wind edit and temporal comparison offers alternatives", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Tutorial Mode", exact: true })
    .click();
  await page.getByLabel("Scenario preset").selectOption("shadow");
  await page.getByLabel("Wind from · degrees").fill("90");
  await page.getByRole("button", { name: "Run analysis" }).click();
  await expect(
    page.getByRole("heading", { name: "Downwind pathways" }),
  ).toBeVisible();
  const lines = page.locator('.leaflet-overlay-pane path[stroke="#68f9c3"]');
  await expect(lines.first()).toBeVisible();
  const old = await lines.first().getAttribute("d");
  await page.getByRole("button", { name: "Control room" }).click();
  await page.getByLabel("Wind from · degrees").fill("270");
  await page.getByRole("button", { name: "Run analysis" }).click();
  await expect.poll(() => lines.first().getAttribute("d")).not.toBe(old);
  await page.getByRole("link", { name: "Parallel Universe" }).click();
  await expect(
    page.getByRole("heading", { name: "Comparable days" }),
  ).toBeVisible();
  await expect(page.locator("tbody tr").first()).toBeVisible();
});
test("desktop briefing renders the map and records a visual check", async ({
  page,
}, info) => {
  await page.goto("/");
  await expect(page.locator(".leaflet-container")).toBeVisible();
  await expect(page.getByText("Processed Unavailable")).toHaveCount(0, {
    timeout: 60000,
  });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: info.outputPath("briefing.png"),
    fullPage: true,
    animations: "disabled",
  });
});
