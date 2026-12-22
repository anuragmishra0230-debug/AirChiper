import { expect, test } from "@playwright/test";
test.use({
  geolocation: { latitude: 28.609864, longitude: 77.209133 },
  permissions: ["geolocation"],
});
test("permissioned location is coarsened before transmission", async ({
  page,
}) => {
  const seen: unknown[] = [];
  page.on("request", (r) => {
    if (r.url().endsWith("/api/analysis")) seen.push(r.postDataJSON());
  });
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Device region" }),
  ).toBeVisible();
  await expect
    .poll(() =>
      seen.some(
        (x) =>
          (x as { place?: { lat: number; lon: number } }).place?.lat === 28.6,
      ),
    )
    .toBe(true);
  expect(JSON.stringify(seen)).not.toContain("28.609864");
});
test("visible console automatically polls its backend", async ({ page }) => {
  let requests = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/api/analysis")) requests++;
  });
  await page.goto("/");
  await expect(page.locator(".update-stamp")).not.toContainText("Unavailable", {
    timeout: 60000,
  });
  await page.getByLabel("LiveSync interval").selectOption("20");
  const first = requests;
  await expect
    .poll(() => requests, { timeout: 28000, intervals: [500, 1000] })
    .toBeGreaterThan(first);
});
