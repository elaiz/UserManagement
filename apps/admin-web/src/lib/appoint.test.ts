import { describe, expect, it } from "vitest"
import { appointEmptyMessage } from "@/lib/appoint"

const page = (total: number) => ({ items: [], total, offset: 0, limit: 25 })

describe("appointEmptyMessage", () => {
  it("does not claim every member is an administrator when more members remain", () => {
    expect(appointEmptyMessage(page(240), "", 200)).toBe(
      "No appointable members on this page. Search or go to another page.",
    )
  })

  it("reports when every loaded member is already an administrator", () => {
    expect(appointEmptyMessage(page(3), "", 3)).toBe(
      "Every member is already an administrator.",
    )
  })

  it("uses search-specific copy when a query is active", () => {
    expect(appointEmptyMessage(page(0), "ann", 1)).toBe(
      "No matching members who can be appointed.",
    )
  })
})
