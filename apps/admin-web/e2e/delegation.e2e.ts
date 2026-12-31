import { expect, test } from "./support/offline"
import { apiAs, persona, personPath, signInAs } from "./support/personas"

const SHARED = "dev|shared"

test.afterEach(async ({ request }) => {
  // Leave Org B as seeded: dev|shared is a viewer, never an administrator.
  await apiAs(request, "platform", "DELETE", `/v1/platform/organizations/org_b/administrators/${encodeURIComponent(SHARED)}`)
})

test("platform appoints and revokes the shared member as Org B administrator", async ({ page, request }) => {
  const sharedEmail = persona("shared_org_b").email
  const orgBAdminEmail = persona("org_b_admin").email
  await signInAs(page, "platform", "/organizations/org_b")

  const admins = page.getByRole("region", { name: "Administrators" })
  const adminTable = admins.getByRole("table", { name: "Administrators of Org B" })
  await expect(adminTable.getByRole("row").filter({ hasText: orgBAdminEmail })).toBeVisible()
  await expect(adminTable.getByRole("row").filter({ hasText: sharedEmail })).toHaveCount(0)

  await admins.getByRole("combobox", { name: /^Member\b/ }).selectOption({ label: sharedEmail })
  await admins.getByRole("button", { name: "Appoint administrator" }).click()
  const appoint = page.getByRole("alertdialog")
  await expect(appoint).toContainText(`Appoint ${sharedEmail} as administrator of Org B?`)
  await appoint.getByRole("button", { name: "Appoint administrator" }).click()
  await expect(
    page.getByRole("status").filter({ hasText: `${sharedEmail} is now an administrator of Org B.` }),
  ).toBeVisible()

  await page.reload()
  const sharedRow = adminTable.getByRole("row").filter({ hasText: sharedEmail })
  await expect(sharedRow).toBeVisible()

  // Another active administrator remains, so no warning is shown.
  await sharedRow.getByRole("button", { name: "Revoke" }).click()
  const revoke = page.getByRole("alertdialog")
  await expect(revoke).toContainText(`Revoke administrator for ${sharedEmail}?`)
  await expect(revoke.getByText(/^Warning:/)).toHaveCount(0)
  await revoke.getByRole("button", { name: "Revoke administrator" }).click()
  await expect(
    page.getByRole("status").filter({ hasText: `${sharedEmail} is no longer an administrator of Org B.` }),
  ).toBeVisible()

  await page.reload()
  await expect(adminTable.getByRole("row").filter({ hasText: sharedEmail })).toHaveCount(0)

  // Revoking the last administrator would warn; cancel leaves it in place.
  await adminTable.getByRole("row").filter({ hasText: orgBAdminEmail }).getByRole("button", { name: "Revoke" }).click()
  const lastAdmin = page.getByRole("alertdialog")
  await expect(lastAdmin).toContainText("Org B will have no active administrator.")
  await lastAdmin.getByRole("button", { name: "Cancel" }).click()
  await expect(adminTable.getByRole("row").filter({ hasText: orgBAdminEmail })).toBeVisible()

  const identity = await apiAs(request, "platform", "GET", `/v1/platform/identities/${encodeURIComponent(SHARED)}`)
  const entry = (await identity.json()) as {
    memberships: { organization_id: string; roles: string[]; status: string }[]
  }
  const orgB = entry.memberships.find((item) => item.organization_id === "org_b")
  expect(orgB).toMatchObject({ roles: ["viewer"], status: "active" })

  await page.goto(personPath(SHARED))
  const orgBCard = page.getByRole("region", { name: "Org B", exact: true })
  await expect(orgBCard.locator("dd").first()).toHaveText("viewer")
  await expect(orgBCard.getByText("Administrator", { exact: true })).toHaveCount(0)
})
