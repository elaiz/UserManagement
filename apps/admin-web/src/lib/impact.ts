import type { AdminUser, DirectoryEntry } from "@/api/client"
import { appsLabel, removedApps } from "@/lib/apps"

/** Copy for a confirmation dialog: what changes, and in which scope. */
export type Impact = {
  title: string
  description: string
  details: string[]
  warnings: string[]
  confirmLabel: string
  destructive: boolean
}

type OrganizationRef = { name: string }

function noActiveAdminWarning(organizationName: string): string {
  return `${organizationName} will have no active administrator. Only a platform administrator can appoint a new one.`
}

export function deactivateImpact(
  organization: OrganizationRef,
  memberCount: number | null,
): Impact {
  return {
    title: `Deactivate ${organization.name}?`,
    description:
      "Access through this organization stops for every member until it is reactivated. Memberships, roles, and app grants are kept.",
    details: [
      memberCount === null
        ? "The member count could not be loaded."
        : `${memberCount} ${memberCount === 1 ? "member is" : "members are"} affected.`,
    ],
    warnings: [],
    confirmLabel: "Deactivate organization",
    destructive: true,
  }
}

/** Null when no app is removed, so the change needs no confirmation. */
export function allowedAppsImpact(
  organization: OrganizationRef,
  before: readonly string[],
  after: readonly string[],
): Impact | null {
  const removed = removedApps(before, after)
  if (removed.length === 0) {
    return null
  }
  return {
    title: `Remove ${appsLabel(removed)} from ${organization.name}?`,
    description:
      "Members' stored grants for the removed apps stay in place but stop working, because the allowed apps cap what members of this organization can use. Its administrators can no longer grant them.",
    details: [`Before: ${appsLabel(before)}`, `After: ${appsLabel(after)}`],
    warnings:
      after.length === 0
        ? ["No apps will be allowed. Members lose all app access through this organization."]
        : [],
    confirmLabel: "Save allowed apps",
    destructive: true,
  }
}

/** Active administrators left in the organization once `targetId` is excluded. */
export function remainingActiveAdmins(admins: readonly AdminUser[], targetId: string): number {
  return admins.filter(
    (admin) => admin.id !== targetId && admin.status === "active" && admin.apps.includes("usm"),
  ).length
}

export function revokeAdminImpact(
  organization: OrganizationRef,
  email: string,
  remainingAdmins: number,
): Impact {
  return {
    title: `Revoke administrator for ${email}?`,
    description: `${email} keeps the membership in ${organization.name} and any viewer or editor role, but can no longer manage members there.`,
    details: [],
    warnings: remainingAdmins === 0 ? [noActiveAdminWarning(organization.name)] : [],
    confirmLabel: "Revoke administrator",
    destructive: true,
  }
}

export function designateAdminImpact(organization: OrganizationRef, email: string): Impact {
  return {
    title: `Appoint ${email} as administrator of ${organization.name}?`,
    description: `${email} can invite and manage members, roles, apps, and suspensions in ${organization.name} only. UserManagement access is added to the membership if missing.`,
    details: [],
    warnings: [],
    confirmLabel: "Appoint administrator",
    destructive: false,
  }
}

export function accountDisableImpact(entry: DirectoryEntry): Impact {
  const details = entry.memberships.map(
    (membership) =>
      `Organization: ${membership.organization_name ?? membership.organization_id} (${membership.status})`,
  )
  details.push(`Personal access (${appsLabel(entry.personal.apps)})`)
  return {
    title: `Disable the account for ${entry.email}?`,
    description:
      "This blocks the identity everywhere: every membership and personal access stop working until the account is enabled. Membership statuses are not changed.",
    details,
    warnings: [],
    confirmLabel: "Disable account",
    destructive: true,
  }
}

export function membershipSuspendImpact(email: string, organizationName: string): Impact {
  return {
    title: `Suspend ${email} in ${organizationName}?`,
    description: `Access through ${organizationName} stops. Other memberships, personal access, and the account are not changed.`,
    details: [],
    warnings: [],
    confirmLabel: `Suspend in ${organizationName}`,
    destructive: true,
  }
}

/**
 * `remainingAdmins` is the active administrator count left in the organization
 * after removal, or null when unknown or the person is not an administrator.
 */
export function removeMembershipImpact(
  entry: DirectoryEntry,
  organizationId: string,
  remainingAdmins: number | null = null,
): Impact {
  const membership = entry.memberships.find((item) => item.organization_id === organizationId)
  const name = membership?.organization_name ?? organizationId
  const warnings: string[] = []
  if (entry.memberships.length === 1 && membership) {
    warnings.push("This is the only membership. The person becomes independent.")
  }
  if (membership?.roles.includes("admin") && remainingAdmins === 0) {
    warnings.push(noActiveAdminWarning(name))
  }
  return {
    title: `Remove ${entry.email} from ${name}?`,
    description: `The membership in ${name} and its roles and apps are deleted. Personal access, the account, and other memberships are not changed.`,
    details: [],
    warnings,
    confirmLabel: "Remove membership",
    destructive: true,
  }
}
