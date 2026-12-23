import { expect, test } from "@playwright/test";

const demoEmail = process.env.E2E_DEMO_EMAIL ?? "demo.admin@demo.testflow.org";
const demoPassword = process.env.E2E_DEMO_PASSWORD ?? "DemoAdmin!2026";

test("shows honest sign-in gate unauthenticated and loads live routes after login", async ({
  page,
}) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (err) => pageErrors.push(String(err)));

  await page.goto("/");
  await expect(page.getByText("TestFlow").first()).toBeVisible();
  await expect(page.getByText(/Sign in to view live QA metrics/i)).toBeVisible();
  await expect(page.getByText(/API:\s*Online/i)).toBeVisible();
  await expect(page.getByText(/DB:\s*Connected/i)).toBeVisible();

  await page.goto("/login");
  await expect(page.getByRole("heading", { name: /Sign in to TestFlow/i })).toBeVisible();
  await page.locator("input[type='email']").fill(demoEmail);
  await page.locator("input[type='password']").fill(demoPassword);
  await page.locator("button[type='submit']").click();

  await page.waitForURL("**/");
  await expect(page.getByText(/Executions per day/i)).toBeVisible();

  await page.getByRole("link", { name: "Projects", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();

  await page.getByRole("link", { name: "Schedules", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Scheduled Tests" })).toBeVisible();

  await page.getByRole("link", { name: "Bugs", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Bug Tracker" })).toBeVisible();

  expect(pageErrors).toEqual([]);
});
