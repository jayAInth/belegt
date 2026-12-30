import "server-only";
import type { IncomingMessage } from "node:http";
import { createBrotliDecompress, createGunzip, createInflate } from "node:zlib";
import robotsParser from "robots-parser";
import { cleanText, decode, readHtml } from "./html";
import { checkUrl, get, internet, type Network } from "./netguard";
import { FetchProblem } from "./problem";

export const LIMITS = {
  bytes: 3_000_000,
  robotsBytes: 500_000,
  chars: 150_000,
  minChars: 200,
  redirects: 5,
  /** Longest pause between two requests that we keep for a site, in seconds. Above it the page is not read. */
  crawlDelay: 60,
  /** Longer pauses than this are not waited for here: the caller comes back later with `cleared`. */
  inlineDelay: 3,
  pageMs: 20_000,
  totalMs: 45_000,
};
export type Limits = typeof LIMITS;
export type ReadPage = { url: string; title: string; publisher: string; text: string };

/** robots.txt allows `url`, but only after a pause. Calling again with `cleared: true` then skips robots.txt. */
export class PauseNeeded extends Error {
  constructor(
    readonly url: string,
    readonly seconds: number,
  ) {
    super("pause");
  }
}

const agent = () => process.env.BELEGT_USER_AGENT?.trim() || "Belegt/0.2 (+https://github.com/jayAInth/belegt)";

/** Opens one page politely and returns its text. Every refusal is a FetchProblem with a reason. */
export async function readPage(
  input: string,
  signal: AbortSignal,
  net: Network = internet,
  limits: Limits = LIMITS,
  cleared = false,
): Promise<ReadPage> {
  const total = AbortSignal.any([signal, AbortSignal.timeout(limits.totalMs)]);
  try {
    let url = checkUrl(input);
    url.hash = "";
    for (let hop = 0; hop <= limits.redirects; hop++) {
      if (hop > 0 || !cleared) {
        const pause = await mayRead(url, net, total, limits);
        if (pause > limits.inlineDelay) throw new PauseNeeded(url.href, pause);
        await wait(pause * 1000, total);
      }
      const { res, body } = await load(url, net, total, limits.bytes, limits);
      const status = res.statusCode ?? 0;
      if (isRedirect(res)) {
        url = checkUrl(new URL(res.headers.location!, url).href);
        continue;
      }
      if (status === 401 || status === 403 || status === 407) throw new FetchProblem("login");
      if (status === 404 || status === 410) throw new FetchProblem("not_found");
      if (status !== 200) throw new FetchProblem("http_error");
      return { url: url.href, ...toText(url, res.headers["content-type"] ?? "", body, limits) };
    }
    throw new FetchProblem("too_many_redirects");
  } catch (e) {
    if (e instanceof FetchProblem || e instanceof PauseNeeded) throw e;
    if (signal.aborted) throw e;
    throw new FetchProblem(total.aborted || (e instanceof Error && e.name === "TimeoutError") ? "timeout" : "network_error");
  }
}

function toText(url: URL, contentType: string, body: Buffer, limits: Limits) {
  const type = contentType.split(";")[0]!.trim().toLowerCase();
  if (type === "application/pdf") throw new FetchProblem("pdf");
  if (type === "text/plain") {
    const text = cleanText(decode(body, contentType)).slice(0, limits.chars);
    if (text.length < limits.minChars) throw new FetchProblem("no_text");
    return { title: url.hostname, publisher: url.hostname, text };
  }
  if (type !== "text/html" && type !== "application/xhtml+xml") throw new FetchProblem("unsupported_type");
  const page = readHtml(decode(body, contentType));
  if (page.password && page.text.length < 1_500) throw new FetchProblem("login");
  if (page.text.length < limits.minChars) throw new FetchProblem(page.scripts > 0 ? "needs_script" : "no_text");
  return { title: page.title || url.hostname, publisher: page.publisher || url.hostname, text: page.text.slice(0, limits.chars) };
}

/** Checks robots.txt and returns the pause in seconds that the site asks for. */
async function mayRead(url: URL, net: Network, signal: AbortSignal, limits: Limits): Promise<number> {
  const home = new URL("/robots.txt", url);
  let at = home;
  let rules = "";
  for (let hop = 0; hop <= limits.redirects; hop++) {
    let loaded: Loaded;
    try {
      loaded = await load(at, net, signal, limits.robotsBytes, limits);
    } catch (e) {
      if (e instanceof FetchProblem && e.reason === "blocked_address") throw e;
      if (signal.aborted) throw e;
      if (isNoSuchHost(e)) throw new FetchProblem("network_error");
      throw new FetchProblem("robots_unavailable"); // RFC 9309, 2.3.1.4: unreachable means "do not fetch"
    }
    const status = loaded.res.statusCode ?? 0;
    if (isRedirect(loaded.res)) {
      at = checkUrl(new URL(loaded.res.headers.location!, at).href);
      continue;
    }
    if (status >= 500 || status === 429) throw new FetchProblem("robots_unavailable");
    if (status < 400) rules = loaded.body.toString("utf8");
    break;
  }
  const robots = robotsParser(home.href, rules);
  if (robots.isAllowed(url.href, agent()) === false) throw new FetchProblem("robots_disallowed");
  const delay = robots.getCrawlDelay(agent()) ?? 0;
  if (delay > limits.crawlDelay) throw new FetchProblem("crawl_delay");
  return delay;
}

const isNoSuchHost = (e: unknown) => ["ENOTFOUND", "ECONNREFUSED", "EAI_AGAIN"].includes((e as { code?: string })?.code ?? "");
const isRedirect = (r: IncomingMessage) => [301, 302, 303, 307, 308].includes(r.statusCode ?? 0) && Boolean(r.headers.location);
type Loaded = { res: IncomingMessage; body: Buffer };

async function load(url: URL, net: Network, signal: AbortSignal, maxBytes: number, limits: Limits): Promise<Loaded> {
  // Covers the whole transfer, so a page that drips slowly cannot hold the request.
  const own = AbortSignal.any([signal, AbortSignal.timeout(limits.pageMs)]);
  try {
    const res = await get(
      url,
      { "user-agent": agent(), accept: "text/html,text/plain;q=0.8", "accept-language": "de,en;q=0.5", "accept-encoding": "gzip, deflate, br" },
      net,
      own,
    );
    if (isRedirect(res)) {
      res.destroy();
      return { res, body: Buffer.alloc(0) };
    }
    return { res, body: await drain(res, maxBytes) };
  } catch (e) {
    if (own.aborted && !signal.aborted) throw new FetchProblem("timeout");
    throw e;
  }
}

/** Counts unpacked bytes, so a small file that unpacks to gigabytes stops here too. */
async function drain(res: IncomingMessage, maxBytes: number): Promise<Buffer> {
  const encoding = (res.headers["content-encoding"] ?? "identity").trim().toLowerCase();
  const unpack = { gzip: createGunzip, "x-gzip": createGunzip, deflate: createInflate, br: createBrotliDecompress }[encoding];
  if (!unpack && encoding !== "identity") throw new FetchProblem("unsupported_type");
  const stream = unpack ? res.pipe(unpack()) : res;
  if (unpack) res.once("error", (e) => stream.destroy(e));
  const chunks: Buffer[] = [];
  let size = 0;
  try {
    for await (const chunk of stream as AsyncIterable<Buffer>) {
      if ((size += chunk.length) > maxBytes) throw new FetchProblem("too_large");
      chunks.push(chunk);
    }
  } finally {
    res.destroy();
  }
  return Buffer.concat(chunks);
}

const wait = (ms: number, signal: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    if (signal.aborted) return reject(signal.reason);
    if (ms <= 0) return resolve();
    const timer = setTimeout(resolve, ms);
    signal.addEventListener("abort", () => (clearTimeout(timer), reject(signal.reason)), { once: true });
  });
