import "server-only";
import { lookup } from "node:dns/promises";
import { request as httpRequest, type IncomingMessage } from "node:http";
import { request as httpsRequest } from "node:https";
import { BlockList, connect as tcpConnect, isIP, type Socket } from "node:net";
import { connect as tlsConnect } from "node:tls";
import { FetchProblem } from "./problem";

/**
 * Outbound requests that cannot reach private networks. Port of `src/belegt/netguard.py`.
 *
 * The check happens where the connection is opened: the name is resolved once, every returned address
 * is checked, and the connection goes to that checked address. This covers redirects (each opens a new
 * connection through here) and DNS changes (there is no second lookup between check and use).
 */
const blocked = new BlockList();
for (const net of [
  "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
  "192.0.0.0/24", "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16", "198.18.0.0/15",
  "198.51.100.0/24", "203.0.113.0/24", "224.0.0.0/4", "240.0.0.0/4",
]) add(net, "ipv4");
// Only 2000::/3 is public IPv6. Inside it, these are reserved or carry an IPv4 address that may be private.
for (const net of ["2001::/23", "2001:db8::/32", "2002::/16", "3fff::/20"]) add(net, "ipv6");
const publicV6 = new BlockList();
publicV6.addSubnet("2000::", 3, "ipv6");

function add(net: string, family: "ipv4" | "ipv6") {
  const [address, prefix] = net.split("/");
  blocked.addSubnet(address!, Number(prefix), family);
}

export function isPublic(address: string): boolean {
  const version = isIP(address);
  if (version === 4) return !blocked.check(address, "ipv4");
  // Mapped forms such as ::ffff:127.0.0.1 are outside 2000::/3 and refused with the rest.
  return version === 6 && publicV6.check(address, "ipv6") && !blocked.check(address, "ipv6");
}

/** Accepts only http(s) on ports 80 and 443 without credentials. The parsed form is used from here on. */
export function checkUrl(input: string): URL {
  let url: URL;
  try {
    url = new URL(input);
  } catch {
    throw new FetchProblem("bad_url");
  }
  if ((url.protocol !== "http:" && url.protocol !== "https:") || !url.hostname) throw new FetchProblem("bad_url");
  if (url.username || url.password) throw new FetchProblem("blocked_address");
  if (url.port && url.port !== "80" && url.port !== "443") throw new FetchProblem("blocked_address");
  return url;
}

export type Network = {
  resolve(host: string): Promise<string[]>;
  connect(address: string, port: number, signal: AbortSignal): Promise<Socket>;
};

export const internet: Network = {
  resolve: async (host) => (await lookup(host, { all: true, verbatim: true })).map((a) => a.address),
  connect: (address, port, signal) =>
    new Promise((resolve, reject) => {
      const socket = tcpConnect({ host: address, port, signal });
      const timer = setTimeout(() => socket.destroy(new Error("connect timeout")), 8_000);
      socket.once("connect", () => {
        clearTimeout(timer);
        // Second lock: the peer the system really connected to.
        if (isPublic(socket.remoteAddress ?? "")) return resolve(socket);
        socket.destroy();
        reject(new FetchProblem("blocked_address"));
      });
      socket.once("error", (e) => {
        clearTimeout(timer);
        reject(e);
      });
    }),
};

async function open(url: URL, net: Network, signal: AbortSignal): Promise<Socket> {
  const host = url.hostname.replace(/^\[|\]$/g, "");
  const addresses = isIP(host) ? [host] : await net.resolve(host);
  // One private address among public ones is enough to refuse the host.
  if (addresses.some((a) => !isPublic(a))) throw new FetchProblem("blocked_address");
  const port = Number(url.port) || (url.protocol === "https:" ? 443 : 80);
  let error: unknown = new FetchProblem("network_error");
  for (const address of addresses.slice(0, 4)) {
    try {
      return await net.connect(address, port, signal);
    } catch (e) {
      if (e instanceof FetchProblem || signal.aborted) throw e;
      error = e;
    }
  }
  throw error;
}

/** One GET without cookies, credentials, proxy settings or automatic redirects. */
export async function get(url: URL, headers: Record<string, string>, net: Network, signal: AbortSignal): Promise<IncomingMessage> {
  const socket = await open(url, net, signal);
  const secure = url.protocol === "https:";
  const host = url.hostname.replace(/^\[|\]$/g, "");
  return new Promise((resolve, reject) => {
    const req = (secure ? httpsRequest : httpRequest)({
      method: "GET",
      path: url.pathname + url.search,
      headers: { ...headers, host: url.host, connection: "close" },
      signal,
      // The certificate is checked against the name in the address, not against the IP address.
      createConnection: () => (secure ? tlsConnect({ socket, ...(isIP(host) ? { host } : { servername: host }) }) : socket),
    });
    req.once("response", resolve);
    req.once("error", (e) => {
      socket.destroy();
      reject(e);
    });
    req.end();
  });
}
