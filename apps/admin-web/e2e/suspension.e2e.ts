import { expect, test } from "./support/offline"
import { apiAs, persona, personPath, signInAs, userPath } from "./support/personas"

const SHARED = "dev|shared"

test.afterEach(async ({ request }) => {
  // Leave dev|shared enabled and active in Org A, as seeded.
  const user = encodeURIComponent(SHARED)
  await apiAs(request, "platform", "POST", `/v1/platform/users/${user}/enable`, { scope: "account" })
  await apiAs(request, "platform", "POST", `/v1/platform/users/${user}/enable`, {
    scope: "membership",
    organization_id: "org_a",
  })
})

test("membership suspension in Org A versus account disable", async ({ page }) => {
  const sharedEmail = persona("shared_org_a").email

  await signInAs(page, "org_a_admin", userPath(SHARED, "org_a"))
  await page.getByRole("button", { name: "Suspend in this organization" }).click()
  const suspend = page.getByRole("alertdialog")
  await expect(suspend).toContainText(`Suspend ${sharedEmail} in org_a?`)
  await suspend.getByRole("button", { name: "Suspend in org_a" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Membership in org_a suspended." })).toBeVisible()
  await page.reload()
  await expect(page.getByRole("button", { name: "Restore in this organization" })).toBeVisible()
  await expect(page.getByText("disabled", { exact: true })).toBeVisible()

  await signInAs(page, "org_b_admin", "/users")
  await expect(
    page.getByRole("table", { name: "Members of org_b" }).getByRole("row").filter({ hasText: sharedEmail }),
  ).toContainText("active")

  await signInAs(page, "platform", personPath(SHARED))
  const orgA = page.getByRole("region", { name: "Org A", exact: true })
  const orgB = page.getByRole("region", { name: "Org B", exact: true })
  await expect(orgA.getByText("disabled", { exact: true })).toBeVisible()
  await expect(orgB.getByText("active", { exact: true })).toBeVisible()

  await page.getByRole("button", { name: "Disable account" }).click()
  const disable = page.getByRole("alertdialog")
  await expect(disable).toContainText("Organization: Org A (disabled)")
  await expect(disable).toContainText("Organization: Org B (active)")
  await disable.getByRole("button", { name: "Disable account" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Account disabled." })).toBeVisible()
  await page.reload()
  await expect(page.getByRole("button", { name: "Enable account" })).toBeVisible()
  // Membership statuses stay raw under an account block.
  await expect(orgB.getByText("active", { exact: true })).toBeVisible()

  await page.getByRole("button", { name: "Enable account" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Account enabled." })).toBeVisible()
  await page.reload()
  await expect(page.getByRole("button", { name: "Disable account" })).toBeVisible()
  await expect(orgA.getByText("disabled", { exact: true })).toBeVisible()
  await expect(orgA.getByRole("button", { name: "Restore in Org A" })).toBeVisible()
  await expect(orgB.getByRole("button", { name: "Suspend in Org B" })).toBeVisible()

  await orgA.getByRole("button", { name: "Restore in Org A" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Membership in Org A restored." })).toBeVisible()
  await page.reload()
  await expect(orgA.getByRole("button", { name: "Suspend in Org A" })).toBeVisible()
})
