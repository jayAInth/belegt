/** Why a page could not be used. The interface has a text for each code. */
export const REASONS = [
  "bad_url", "blocked_address", "robots_disallowed", "robots_unavailable", "crawl_delay", "login", "http_error",
  "not_found", "pdf", "unsupported_type", "too_large", "timeout", "network_error", "too_many_redirects", "needs_script",
  "no_text",
] as const;
export type Reason = (typeof REASONS)[number];

export class FetchProblem extends Error {
  constructor(readonly reason: Reason) {
    super(reason);
  }
}
