import type { DirectoryPage } from "@/api/client"

export function appointEmptyMessage(
  page: DirectoryPage,
  search: string,
  adminCount: number,
): string {
  if (search) {
    return "No matching members who can be appointed."
  }
  if (page.total === 0) {
    return "There are no members."
  }
  if (page.total <= adminCount) {
    return "Every member is already an administrator."
  }
  return "No appointable members on this page. Search or go to another page."
}
