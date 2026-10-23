import { expect, test, type Page } from "@playwright/test";

// Runs against the real backend + worker with AI_PROVIDER=fake (offline, deterministic), see .github/workflows/e2e.yml.
const V1 = `Refund Policy 2027
Customers may request a full refund within 14 days of purchase.
Contact: Amina Yusuf, Billing Lead, amina.yusuf@example.com
Action: Finance updates the refund calculator before March 1, 2027.`;
const V2 = `Refund Policy 2028
Customers may request a full refund within 30 days of purchase.
Contact: Amina Yusuf, Billing Lead, amina.yusuf@example.com`;

async function upload(page: Page, name: string, text: string) {
  await page.goto("/documents");
  await page.getByLabel(/^File \(PDF/).setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(text) });
  await page.getByRole("button", { name: "Upload", exact: true }).click();
  await expect(page.getByText("Uploaded.")).toBeVisible();
}

test("register → workspace → upload → index → search → cited answer → extract → compare", async ({ page }) => {
  const email = `e2e-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("E2E User");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("e2e-correct-horse-battery");
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(page).toHaveURL(/\/workspaces/);
  await page.getByLabel("New workspace name").fill("E2E workspace");
  await page.getByRole("button", { name: "Create", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Workspace" })).toBeVisible();

  await page.goto("/settings");
  await page.getByLabel("Allow AI processing for this workspace").check();
  await expect(page.getByLabel("Allow AI processing for this workspace")).toBeChecked();

  await upload(page, "policy-2027.txt", V1);
  await upload(page, "policy-2028.txt", V2);

  // The worker indexes in the background: retry the search until the passage shows up.
  await page.goto("/search");
  await page.getByLabel("Search your documents").fill("refund within 14 days");
  await expect(async () => {
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(page.getByRole("link", { name: "policy-2027" }).first()).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 60_000 });
  await expect(page.getByText("hybrid search")).toBeVisible();

  await page.goto("/assistant");
  await page.getByRole("button", { name: "New conversation" }).click();
  await page.getByLabel("Your question").fill("How many days do customers have for a refund in 2027?");
  await page.getByRole("button", { name: "Ask" }).click();
  const source = page.getByRole("list", { name: "Sources" }).getByRole("link").first();
  await expect(source).toContainText("[S1]");
  await source.click();
  await expect(page).toHaveURL(/\/documents\/[a-f0-9]{24}\?rev=/);
  await expect(page.getByRole("heading", { name: "Preview" })).toBeVisible();

  await page.goto("/ai-tools");
  await page.locator("#extract-doc").selectOption({ label: "policy-2027" });
  await page.locator("#extract-preset").selectOption("key_dates");
  await page.getByRole("button", { name: "Extract", exact: true }).click();
  await expect(page).toHaveURL(/\/ai-tools\/[a-f0-9]{24}/);
  await expect(page.getByRole("cell", { name: "March 1, 2027" })).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("button", { name: "Export JSON" })).toBeVisible();

  await page.goto("/ai-tools");
  await page.locator("#left-doc").selectOption({ label: "policy-2027" });
  await page.locator("#right-doc").selectOption({ label: "policy-2028" });
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("Differ").first()).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("link", { name: "L1" }).first()).toBeVisible();
});
