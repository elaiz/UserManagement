import { expect, test } from "./support/offline"
import { signInAs, uniqueSuffix } from "./support/personas"

test("platform onboards an independent person, attaches Org B, and removes it", async ({ page }) => {
  const suffix = uniqueSuffix()
  const email = `usm33-independent-${suffix}@local`
  const subject = `google-oauth2|usm33-e2e-${suffix}`
  await signInAs(page, "platform", "/people")

  const onboard = page.getByRole("region", { name: "Invite independent user" })
  await onboard.getByLabel("Email", { exact: true }).fill(email)
  await onboard.getByLabel("Auth0 subject (optional)").fill(subject)
  await onboard.getByRole("button", { name: "Invite independent user" }).click()
  await expect(page).toHaveURL((url) => decodeURIComponent(url.pathname) === `/people/${subject}`)
  await expect(page.getByRole("heading", { level: 2, name: email })).toBeVisible()
  await expect(page.getByText("Independent", { exact: true })).toBeVisible()
  const detailUrl = page.url()

  const personal = page.getByRole("region", { name: "Personal access" })
  const personalRole = personal.getByRole("combobox", { name: /^Personal role\b/ })
  await expect(personalRole).toHaveValue("viewer")
  await expect(personal.getByRole("checkbox", { name: "UserManagement" })).toBeChecked()
  await expect(personal.getByRole("checkbox", { name: "MultiProcessor" })).not.toBeChecked()

  // A second identity with the same pinned subject is rejected (409).
  await page.goto("/people")
  await onboard.getByLabel("Email", { exact: true }).fill(`usm33-duplicate-${suffix}@local`)
  await onboard.getByLabel("Auth0 subject (optional)").fill(subject)
  await onboard.getByRole("button", { name: "Invite independent user" }).click()
  await expect(onboard.getByRole("alert")).toContainText("already exists")

  await page.goto(detailUrl)
  const add = page.getByRole("region", { name: "Add membership" })
  await add.getByRole("combobox", { name: /^Organization\b/ }).selectOption({ label: "Org B" })
  await add.getByRole("button", { name: "Add membership" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Added to Org B as Viewer (invited)." })).toBeVisible()
  await page.reload()
  const orgBCard = page.getByRole("region", { name: "Org B", exact: true })
  await expect(orgBCard).toBeVisible()
  await expect(page.getByText("Independent", { exact: true })).toHaveCount(0)

  await orgBCard.getByRole("button", { name: "Remove membership" }).click()
  const dialog = page.getByRole("alertdialog")
  await expect(dialog).toContainText("This is the only membership. The person becomes independent.")
  await dialog.getByRole("button", { name: "Remove membership" }).click()
  await expect(page.getByRole("status").filter({ hasText: "Removed from Org B." })).toBeVisible()

  await page.reload()
  await expect(page.getByText("Independent", { exact: true })).toBeVisible()
  await expect(page.getByRole("region", { name: "Org B", exact: true })).toHaveCount(0)
  await expect(personalRole).toHaveValue("viewer")
  await expect(personal.getByRole("checkbox", { name: "UserManagement" })).toBeChecked()
  await expect(personal.getByRole("checkbox", { name: "MultiProcessor" })).not.toBeChecked()
})
