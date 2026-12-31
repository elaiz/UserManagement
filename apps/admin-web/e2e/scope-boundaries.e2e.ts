import { expect, test } from "./support/offline"
import { persona, signInAs, trackApiCalls, type PersonaKey } from "./support/personas"

const CLOSED_DASHBOARD = /does not have organization admin or\s+Super Administrator rights/

test.describe("organization admin isolation", () => {
  test("Org A admin lists only Org A members and cannot reach platform views", async ({ page }) => {
    const api = trackApiCalls(page)
    await signInAs(page, "org_a_admin", "/users")

    const members = page.getByRole("table", { name: "Members of org_a" })
    for (const key of ["org_a_admin", "shared_org_a", "nonadmin"] as const) {
      await expect(members.getByRole("cell", { name: persona(key).email, exact: true })).toBeVisible()
    }
    expect(await page.content()).not.toContain(persona("org_b_admin").email)
    await expect(
      page.getByRole("navigation", { name: "Admin sections" }).getByRole("link"),
    ).toHaveText(["Members"])

    for (const path of ["/people", "/organizations", "/people/dev%7Cshared", "/organizations/org_b"]) {
      await page.goto(path)
      await expect(page).toHaveURL(/\/users$/)
      await expect(page.getByRole("table", { name: "Members of org_a" })).toBeVisible()
    }
    expect(api.platform()).toEqual([])
  })

  test("Org B admin lists only Org B members", async ({ page }) => {
    const api = trackApiCalls(page)
    await signInAs(page, "org_b_admin", "/users")

    const members = page.getByRole("table", { name: "Members of org_b" })
    for (const key of ["org_b_admin", "shared_org_b"] as const) {
      await expect(members.getByRole("cell", { name: persona(key).email, exact: true })).toBeVisible()
    }
    const html = await page.content()
    expect(html).not.toContain(persona("org_a_admin").email)
    expect(html).not.toContain(persona("nonadmin").email)
    expect(api.platform()).toEqual([])
  })
})

test.describe("non-admin denial", () => {
  for (const key of ["nonadmin", "independent"] satisfies PersonaKey[]) {
    test(`${key} sees the closed dashboard on every admin route`, async ({ page }) => {
      const api = trackApiCalls(page)
      await signInAs(page, key, "/")
      for (const path of ["/", "/users", "/people", "/organizations"]) {
        await page.goto(path)
        await expect(page).toHaveURL(/\/$/)
        await expect(page.getByText(CLOSED_DASHBOARD)).toBeVisible()
      }
      expect(api.dataResponses()).toEqual([])
      expect(api.platform()).toEqual([])
    })
  }

  test("Viewer fixture sees the closed dashboard", async ({ page }) => {
    const api = trackApiCalls(page)
    await page.goto("/login")
    await page.getByRole("button", { name: "Viewer", exact: true }).click()
    for (const path of ["/", "/users", "/people", "/organizations"]) {
      await page.goto(path)
      await expect(page.getByText(CLOSED_DASHBOARD)).toBeVisible()
    }
    expect(api.dataResponses()).toEqual([])
  })

  test("the shared member is non-admin in both organization contexts", async ({ page }) => {
    const api = trackApiCalls(page)
    for (const key of ["shared_org_a", "shared_org_b"] as const) {
      await signInAs(page, key, "/users")
      await expect(page).toHaveURL(/\/$/)
      await expect(page.getByText(CLOSED_DASHBOARD)).toBeVisible()
    }
    expect(api.dataResponses()).toEqual([])
  })
})

test("platform scope switch clears Org A rows before Org B rows load", async ({ page }) => {
  const nonadminEmail = persona("nonadmin").email
  await signInAs(page, "platform", "/users?org=org_a")
  await expect(
    page.getByRole("table", { name: "Members of org_a" }).getByRole("cell", { name: nonadminEmail, exact: true }),
  ).toBeVisible()

  let release: () => void = () => {}
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route(
    (url) => url.pathname === "/v1/platform/users" && url.searchParams.get("organization_id") === "org_b",
    async (route) => {
      await held
      await route.continue()
    },
  )

  await page.getByLabel("Active organization").selectOption("org_b")
  await expect(page.getByText("Loading members…")).toBeVisible()
  await expect(page.getByText(nonadminEmail, { exact: true })).toHaveCount(0)
  release()

  const orgB = page.getByRole("table", { name: "Members of org_b" })
  await expect(orgB.getByRole("cell", { name: persona("org_b_admin").email, exact: true })).toBeVisible()
  await expect(page.getByText(nonadminEmail, { exact: true })).toHaveCount(0)
})
