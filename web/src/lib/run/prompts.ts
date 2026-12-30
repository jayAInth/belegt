import "server-only";
import data from "@shared/prompts.json";

/** One pass, so braces inside a value are never read as a slot. Same as `_fill` in Python. */
const fill = (template: string, values: Record<string, string>) =>
  template.replace(/\{(\w+)\}/g, (_, slot: string) => {
    const value = values[slot];
    if (value === undefined) throw new Error(`no value for ${slot}`);
    return value;
  });

/** Keeps foreign text from closing its own block or opening another one. */
export const defuse = (text: string) => text.replace(/<(?=\s*\/?\s*(?:quelle|frage))/gi, "‹");

export function prompt(name: "page_extract" | "page_write" | "page_revise", values: Record<string, string>) {
  const { system, user } = data.prompts[name];
  return { system: fill(system, data.rules), user: fill(user, values) };
}

export const sourceBlock = (id: string, title: string, url: string, text: string) =>
  `<quelle id="${id}">\n${`${defuse(title)} | ${defuse(url)}`.replace(/\n/g, " ")}\n${defuse(text)}\n</quelle>`;
