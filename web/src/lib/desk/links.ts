/** What people type or paste into the box for links. The server checks every address again. */
export const PER_REPORT = 3;
export const PER_LIST = 10;

/** People type "www.destatis.de/..." */
const complete = (link: string) => (/^[a-z]+:/i.test(link) ? link : `https://${link}`);

export function isWebAddress(link: string): boolean {
  try {
    const { protocol, hostname } = new URL(link);
    return /^https?:$/.test(protocol) && hostname.includes(".");
  } catch {
    return false;
  }
}

/** One or more links, separated by spaces or line breaks. Returns the first thing that is wrong, or the links. */
export function parseLinks(input: string, existing: string[]): { links: string[] } | { code: string } {
  const parts = input.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return { code: "no_link" };
  const links = parts.map(complete);
  // "kein link" has a space in it: then one of the parts is no address.
  if (!links.every(isWebAddress)) return { code: "bad_url" };
  if (links.some((l, i) => existing.includes(l) || links.indexOf(l) < i)) return { code: "same_link" };
  if (existing.length + links.length > PER_LIST) return { code: "too_many" };
  return { links };
}

export const host = (url: string) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
};

/** The readable end of an address, for a page whose title is not known yet. */
export function shortPath(url: string): string {
  try {
    const { pathname, hostname } = new URL(url);
    const last = decodeURIComponent(pathname).split("/").filter(Boolean).at(-1);
    return last?.replace(/\.(html?|php|aspx?)$/, "").replace(/[-_]+/g, " ") || hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
