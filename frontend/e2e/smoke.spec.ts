import { expect, test } from "@playwright/test";

test("navigates across core TestFlow routes cleanly", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("TestFlow")).toBeVisible();
  await expect(page.getByText("Runs per day")).toBeVisible();

  await page.getByRole("link", { name: "Projects", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();

  await page.getByRole("link", { name: "Bugs", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Bug Tracker" })).toBeVisible();

  await page.goto("/login");
  await expect(page.getByRole("heading", { name: /Sign in to TestFlow/i })).toBeVisible();
});
