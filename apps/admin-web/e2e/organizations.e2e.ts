import { expect, test } from "./support/offline"
import { signInAs, trackApiCalls, uniqueSuffix } from "./support/personas"

test("platform creates, renames, deactivates, and reactivates an organization", async ({ page }) => {
  const api = trackApiCalls(page)
  const name = `USM33 Org ${uniqueSuffix()}`
  const renamed = `${name} Renamed`
  await signInAs(page, "platform", "/organizations")

  const create = page.getByRole("region", { name: "Create organization" })
  await create.getByLabel("Name", { exact: true }).fill(name)
  await create.getByRole("button", { name: "Create organization" }).click()
  await expect(page).toHaveURL(/\/organizations\/org_[0-9a-f]+$/)
  await expect(page.getByRole("heading", { level: 2, name })).toBeVisible()
  const detailUrl = page.url()

  await page.goto("/organizations")
  await create.getByLabel("Name", { exact: true }).fill(name.toLowerCase())
  await create.getByRole("button", { name: "Create organization" }).click()
  await expect(create.getByRole("alert")).toContainText("Name already used")

  await page.goto(detailUrl)
  const settings = page.getByRole("region", { name: "Settings" })
  await settings.getByLabel("Name", { exact: true }).fill(renamed)
  await settings.getByRole("button", { name: "Rename" }).click()
  await expect(page.getByRole("status").filter({ hasText: `Renamed to ${renamed}.` })).toBeVisible()
  await page.reload()
  await expect(page.getByRole("heading", { level: 2, name: renamed })).toBeVisible()

  await settings.getByRole("button", { name: "Deactivate organization" }).click()
  const dialog = page.getByRole("alertdialog")
  await expect(dialog).toContainText(`Deactivate ${renamed}?`)
  await expect(dialog).toContainText("0 members are affected.")
  await dialog.getByRole("button", { name: "Deactivate organization" }).click()
  await expect(page.getByText("Inactive", { exact: true })).toBeVisible()
  await page.reload()
  await expect(page.getByText("Inactive", { exact: true })).toBeVisible()

  await page.goto("/organizations")
  await expect(
    page.getByRole("table", { name: "Organizations" }).getByRole("row").filter({ hasText: renamed }),
  ).toContainText("Inactive")

  await page.goto(detailUrl)
  await page.getByRole("button", { name: "Reactivate organization" }).click()
  await expect(page.getByText("Active", { exact: true })).toBeVisible()
  await page.reload()
  await expect(page.getByText("Active", { exact: true })).toBeVisible()
  await expect(page.getByRole("button", { name: "Deactivate organization" })).toBeVisible()

  expect(api.calls.filter((call) => call.status >= 500)).toEqual([])
})
