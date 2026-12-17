# Auth0 claim, role, and app-id schema

This document is the locked contract for Auth0 token claims used by UserManagement (USM) and MultiProcessor2 (MUL). Both products must interpret a signed-in person the same way. **Do not invent different claim URLs, role names, or app ids.**

Copy or link this file from MultiProcessor2 when that repo exists, so MUL and USM stay on one schema.

No Auth0 dashboard changes belong in the ticket that first published this file (USM-7). Implementing the post-login Action is USM-10.

## Token claims

Custom namespace: `https://elaiz.app/`

| Claim | Type | Example | Meaning |
|-------|------|---------|---------|
| `https://elaiz.app/roles` | string[] | `["admin"]` | viewer, editor, or admin |
| `https://elaiz.app/permissions` | string[] | `["admin:users","host:apps"]` | Fine-grained permissions |
| `https://elaiz.app/apps` | string[] | `["usm","mul"]` | Products this person may open |
| `https://elaiz.app/org_id` | string | `org_test` | Auth0 Organization id |
| `aud` (USM API) | string | `https://api.usm.elaiz.local` | Audience user-admin-service validates |
| `aud` (MUL API) | string | `https://api.mul.elaiz.local` | Audience MUL gateway will validate later |

## App identifiers

| Id | Product | Client type |
|----|---------|-------------|
| `usm` | UserManagement admin website | Auth0 SPA |
| `mul` | MultiProcessor2 Windows desktop host | Auth0 Native |

Future products add a new short id in this table. Do not reuse `usm` or `mul`.

## Roles and permissions

| Role | Permissions granted |
|------|---------------------|
| `viewer` | none of `admin:*` (may still have `host:apps` if `mul` is granted) |
| `editor` | `media:submit`; `host:apps` if `mul` granted |
| `admin` | `admin:users`, `admin:roles`, `admin:apps`, plus editor permissions |

`https://elaiz.app/apps` is independent of role: an admin might have no `mul`; a viewer might have `mul`.

## Who does what

- **UserManagement** is the only product that invites users, assigns roles, and grants app access.
- **MultiProcessor2** enforces claims (hide admin-only actions; refuse APIs). It does not invite users.
- **Auth0** is the IdP. Passwords never live in our databases.

## How claims get on the token

An Auth0 post-login Action copies `app_metadata.roles` / `app_metadata.apps`, derives the `permissions` claim from the role/app mapping above, and copies the Organization id onto the custom claims above. Implementing that Action is **USM-10**; this document only describes the contract.
