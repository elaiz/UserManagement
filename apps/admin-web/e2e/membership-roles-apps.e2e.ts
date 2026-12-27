import { expect, test } from "./support/offline"
import { apiAs, personPath, signInAs, userPath } from "./support/personas"

const SHARED = "dev|shared"

test.afterEach(async ({ request }) => {
  // Restore the seeded Org A grants: editor with UserManagement and MultiProcessor.
  const user = encodeURIComponent(SHARED)
  await apiAs(request, "org_a_admin", "PUT", `/v1/admin/users/${user}/roles`, { roles: ["editor"] })
  await apiAs(request, "org_a_admin", "PUT", `/v1/admin/users/${user}/apps`, { apps: ["usm", "mul"] })
})

test("Org A role and app changes for the shared member leave Org B unchanged", async ({ page }) => {
  await signInAs(page, "org_a_admin", userPath(SHARED, "org_a"))

  const role = page.getByRole("combobox", { name: /^Role\b/ })
  await expect(role).toHaveValue("editor")
  await role.selectOption("viewer")
  await page.getByRole("button", { name: "Save role" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Role saved as Viewer." })).toBeVisible()

  const apps = page.getByRole("group", { name: "Apps in this organization" })
  await expect(apps.getByRole("checkbox", { name: /MultiProcessor/ })).toBeChecked()
  await apps.getByRole("checkbox", { name: /MultiProcessor/ }).uncheck()
  await page.getByRole("button", { name: "Save apps" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Apps saved as UserManagement." })).toBeVisible()

  await page.reload()
  await expect(role).toHaveValue("viewer")
  await expect(apps.getByRole("checkbox", { name: /MultiProcessor/ })).not.toBeChecked()
  await expect(apps.getByRole("checkbox", { name: /UserManagement/ })).toBeChecked()

  await signInAs(page, "platform", personPath(SHARED))
  const orgA = page.getByRole("region", { name: "Org A", exact: true })
  const orgB = page.getByRole("region", { name: "Org B", exact: true })
  await expect(orgA.locator("dd").nth(0)).toHaveText("viewer")
  await expect(orgA.locator("dd").nth(1)).toHaveText("UserManagement")
  await expect(orgB.locator("dd").nth(0)).toHaveText("viewer")
  await expect(orgB.locator("dd").nth(1)).toHaveText("UserManagement")
  await expect(orgB.getByText("active", { exact: true })).toBeVisible()
})

test("MultiProcessor stays outside the Org B ceiling", async ({ page }) => {
  // The platform view loads the ceiling and disables MultiProcessor.
  await signInAs(page, "platform", userPath(SHARED, "org_b"))
  const platformApps = page.getByRole("group", { name: "Apps in this organization" })
  await expect(platformApps.getByRole("checkbox", { name: /MultiProcessor/ })).toBeDisabled()
  await expect(platformApps).toContainText("(not allowed)")

  // Organization admins do not load the ceiling; the API rejects the grant.
  await signInAs(page, "org_b_admin", userPath(SHARED, "org_b"))
  const apps = page.getByRole("group", { name: "Apps in this organization" })
  await apps.getByRole("checkbox", { name: /MultiProcessor/ }).check()
  await page.getByRole("button", { name: "Save apps" }).click()
  await expect(page.getByRole("alert").filter({ hasText: "You are not allowed to make this change in Organization: org_b." })).toBeVisible()

  await page.reload()
  await expect(apps.getByRole("checkbox", { name: /MultiProcessor/ })).not.toBeChecked()
  await expect(apps.getByRole("checkbox", { name: /UserManagement/ })).toBeChecked()
})
