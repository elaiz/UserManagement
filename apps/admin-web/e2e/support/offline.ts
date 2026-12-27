import { expect, test as base } from "@playwright/test"

const EXTERNAL_AUTH_HOSTS: readonly RegExp[] = [
  /(^|\.)auth0\.com$/i,
  /^accounts\.google\.com$/i,
  /(^|\.)googleapis\.com$/i,
]

function isExternalAuth(url: URL): boolean {
  return EXTERNAL_AUTH_HOSTS.some((pattern) => pattern.test(url.hostname))
}

/**
 * Every journey runs offline: requests to Auth0 or Google are aborted and
 * counted, and the test fails if any were attempted.
 */
export const test = base.extend<{ externalAuthRequests: string[] }>({
  externalAuthRequests: [
    async ({ context }, use) => {
      const attempted: string[] = []
      await context.route(isExternalAuth, (route) => {
        attempted.push(route.request().url())
        return route.abort("blockedbyclient")
      })
      await use(attempted)
      expect(attempted, "Auth0 or Google request attempted").toEqual([])
    },
    { auto: true },
  ],
})

export { expect }
