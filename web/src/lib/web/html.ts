import "server-only";
import { Parser } from "htmlparser2";
import { FetchProblem } from "./problem";

const SKIP = new Set([
  "script", "style", "noscript", "template", "svg", "math", "nav", "footer", "aside", "button", "select",
  "textarea", "iframe", "object", "dialog", "video", "audio", "canvas",
]);
const VOID = new Set(["br", "img", "input", "meta", "link", "hr", "wbr", "source", "col", "area", "base", "embed", "track"]);
/** Real pages stay far below this. The parser slows down badly on endless nesting, so it stops there. */
const MAX_DEPTH = 1_000;
const INLINE = new Set([
  "a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "dfn", "em", "font", "i", "kbd", "label", "mark", "q", "s",
  "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var", "wbr", "ins", "del", "img", "td", "th",
]);

export type Page = { title: string; publisher: string; text: string; scripts: number; password: boolean };

/** Readable text of a page. A stream parser without a tree, so nothing here recurses. */
export function readHtml(html: string): Page {
  const all: string[] = [];
  const main: string[] = [];
  const meta: Record<string, string> = {};
  let title = "";
  let scripts = 0;
  let password = false;
  let skip = 0; // open elements inside a skipped one, that one included
  let inMain = 0;
  let inTitle = false;
  let depth = 0;

  const write = (s: string) => {
    all.push(s);
    if (inMain) main.push(s);
  };
  const parser = new Parser(
    {
      onopentag(name, a) {
        if (name === "script") scripts++;
        if (name === "input" && a.type?.toLowerCase() === "password") password = true;
        if (name === "meta") meta[(a.property ?? a.name ?? "").toLowerCase()] ??= a.content ?? "";
        if (name === "title" && !title) inTitle = true;
        if (VOID.has(name)) {
          if (!skip && !INLINE.has(name)) write("\n");
          return;
        }
        if (++depth > MAX_DEPTH) throw new FetchProblem("unsupported_type");
        if (skip) {
          skip++;
          return;
        }
        // Text a reader cannot see is not evidence, and a favourite place for planted instructions.
        const hidden =
          "hidden" in a || a.role === "dialog" || a.role === "navigation" ||
          /display:\s*none|visibility:\s*hidden/i.test(a.style ?? "");
        // A page header holds the menu; a header inside the main text holds the headline and the date.
        if (SKIP.has(name) || hidden || (name === "header" && !inMain)) {
          skip = 1;
          return;
        }
        if (inMain) inMain++;
        else if (name === "main" || name === "article" || a.role === "main") inMain = 1;
        if (!INLINE.has(name)) write("\n");
      },
      ontext(t) {
        if (inTitle) title += t;
        else if (!skip) write(t.replace(/\s+/g, " "));
      },
      onclosetag(name) {
        if (name === "title") inTitle = false;
        if (VOID.has(name)) return;
        depth--;
        if (skip) {
          skip--;
          return;
        }
        if (name === "td" || name === "th") write(" | ");
        else if (!INLINE.has(name)) write("\n");
        if (inMain) inMain--;
      },
    },
    { decodeEntities: true, lowerCaseTags: true },
  );
  parser.write(html);
  parser.end();

  const mainText = cleanText(main.join(""));
  return {
    title: oneLine(meta["og:title"] || title).slice(0, 300),
    publisher: oneLine(meta["og:site_name"] ?? "").slice(0, 120),
    text: mainText.length >= 200 ? mainText : cleanText(all.join("")),
    scripts,
    password,
  };
}

const oneLine = (s: string) => s.replace(/\s+/g, " ").trim();

/** Follows `clean_text` in Python, plus the line breaks and cell marks this reader adds. */
export function cleanText(text: string): string {
  return text
    .replace(/[\u00ad\u200b]/g, "")
    .replace(/\r\n/g, "\n")
    .replace(/(?<=[a-zäöüß])- ?\n(?=[a-zäöüß])/g, "")
    .replace(/[ \t\u00a0\u202f\u2009]+/g, " ")
    .split("\n")
    .map(trimCells)
    .join("\n")
    .replace(/\n{2,}/g, "\n\n")
    .trim();
}

/** Drops the marks of empty cells at both ends of a table row. A loop, because a pattern gets slow on long rows. */
function trimCells(line: string): string {
  let from = 0;
  let to = line.length;
  while (from < to && (line[from] === " " || line[from] === "|")) from++;
  while (to > from && (line[to - 1] === " " || line[to - 1] === "|")) to--;
  return line.slice(from, to);
}

/** Charset from the header, else from the first bytes of the document, else UTF-8. */
export function decode(body: Buffer, contentType: string): string {
  const declared =
    /charset=["']?([\w-]+)/i.exec(contentType)?.[1] ?? /charset=["']?([\w-]+)/i.exec(body.subarray(0, 2048).toString("latin1"))?.[1] ?? "utf-8";
  try {
    return new TextDecoder(declared).decode(body);
  } catch {
    return new TextDecoder().decode(body);
  }
}
