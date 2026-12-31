import type { Page } from "@playwright/test"
import { expect, test } from "./support/offline"
import { uniqueSuffix } from "./support/personas"

// Baseline invite, role change, and theme journeys (USM-25). USM-33 must not
// regress them while adding mixed-account coverage.

async function signInAsFixtureAdmin(page: Page): Promise<void> {
  await page.goto("/login")
  await page.getByRole("button", { name: "Organization admin", exact: true }).click()
  await expect(page).toHaveURL(/\/users$/)
  await expect(page.getByText("Organization: org_local", { exact: true })).toBeVisible()
}

async function inviteViewer(page: Page, email: string): Promise<void> {
  const invite = page.getByRole("region", { name: "Invite member" })
  await invite.getByLabel("Email", { exact: true }).fill(email)
  await invite.getByRole("button", { name: "Invite viewer" }).click()
  await expect(page.getByRole("status").filter({ hasText: `Invited ${email} as viewer.` })).toBeVisible()
}

function memberRow(page: Page, email: string) {
  return page.getByRole("table", { name: "Members of org_local" }).getByRole("row").filter({ hasText: email })
}

test("organization admin invites a viewer and the row survives reload", async ({ page }) => {
  const email = `usm33-invite-${uniqueSuffix()}@local`
  await signInAsFixtureAdmin(page)
  await inviteViewer(page, email)
  await expect(memberRow(page, email)).toContainText("viewer")

  await page.reload()
  await expect(memberRow(page, email)).toContainText("viewer")
  await expect(memberRow(page, email)).toContainText("invited")
})

test("organization admin changes a member from Viewer to Editor", async ({ page }) => {
  const email = `usm33-role-${uniqueSuffix()}@local`
  await signInAsFixtureAdmin(page)
  await inviteViewer(page, email)
  await memberRow(page, email).getByRole("link", { name: "Open" }).click()

  // A wrapping <label> adds the selected option to the name, so match the prefix.
  const role = page.getByRole("combobox", { name: /^Role\b/ })
  await expect(role).toHaveValue("viewer")
  await role.selectOption("editor")
  await page.getByRole("button", { name: "Save role" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Role saved as Editor." })).toBeVisible()

  await page.reload()
  await expect(role).toHaveValue("editor")
  await page.getByRole("link", { name: "Back to members" }).click()
  await expect(memberRow(page, email)).toContainText("editor")
})

test("theme choice persists across reload", async ({ page }) => {
  await signInAsFixtureAdmin(page)
  const control = page
    .getByRole("button", { name: /theme/i })
    .or(page.getByRole("switch", { name: /theme/i }))
    .or(page.getByRole("combobox", { name: /theme/i }))
  test.skip((await control.count()) === 0, "USM-20 theme toggle not shipped")

  await control.first().click()
  const dark = page
    .getByRole("menuitemradio", { name: /dark/i })
    .or(page.getByRole("option", { name: /dark/i }))
    .or(page.getByRole("radio", { name: /dark/i }))
  if ((await dark.count()) > 0) {
    await dark.first().click()
  }
  await page.reload()
  expect(await page.evaluate(() => localStorage.getItem("usm.theme"))).toBe("dark")
  await expect(page.locator("html")).toHaveClass(/\bdark\b/)
})
