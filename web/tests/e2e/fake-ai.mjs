/**
 * A stand-in for the AI service with the same address format. It quotes and writes from what it is sent.
 * Words in the question steer it: "langsam" waits, "leer" finds nothing, "Störung" fails once per step.
 */
import { createServer } from "node:http";

const failed = new Set();

function answer(schema, system, user) {
  const question = /<frage>\n([\s\S]*?)\n<\/frage>/.exec(user)[1];
  if ("findings" in schema.properties) {
    const text = /<quelle[^>]*>\n.*\n([\s\S]*)\n<\/quelle>/.exec(user)[1];
    const quotes = question.includes("leer") ? [] : text.split(/(?<=\.) |\n+/).filter((s) => /\d/.test(s) && s.length > 30).slice(0, 5);
    return { findings: [...quotes, "Dieses Zitat steht auf keiner Seite."].map((quote) => ({ claim: quote, quote })) };
  }
  const ids = [...user.matchAll(/^(E\d+) \[S\d\] (.*?) \| Zitat/gm)];
  if ("sections" in schema.properties) {
    const facts = ids.map(([, id, claim]) => ({ kind: "fact", text: claim, evidence: [id] }));
    const wrong = { kind: "fact", text: "Der Markt wächst jedes Jahr um 99 Prozent.", evidence: [ids[0][1]] };
    const view = { kind: "assessment", text: "Anbieter sollten kleine Betriebe gezielt ansprechen.", evidence: [ids[0][1]] };
    return { title: "Testbericht über Mietroboter", sections: [{ heading: "Verbreitung", sentences: [...facts, wrong] }, { heading: "Folgen für den Vertrieb", sentences: [view] }] };
  }
  const id = /^(A\d+): /m.exec(user)[1];
  return { replacements: [{ id, kind: "fact", text: "Der Markt wächst jedes Jahr um 98 Prozent.", evidence: [ids[0][1]] }] };
}

createServer(async (req, res) => {
  let body = "";
  for await (const chunk of req) body += chunk;
  const { messages, response_format } = body ? JSON.parse(body) : {};
  if (!messages) return res.end("ok");
  const [system, user] = messages.map((m) => m.content);
  const { schema } = response_format.json_schema;
  const key = `${Object.keys(schema.properties)[0]}${/<frage>\n(.*)/.exec(user)?.[1]}`;
  // The app tries twice on its own, so two failures reach the visitor as one.
  if (user.includes("Störung") && !failed.has(`${key}2`)) {
    failed.add(failed.has(key) ? `${key}2` : key);
    return res.writeHead(500).end("{}");
  }
  if (user.includes("langsam")) await new Promise((r) => setTimeout(r, 2500));
  const content = JSON.stringify(answer(schema, system, user));
  res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ choices: [{ message: { content } }], usage: { prompt_tokens: 1, completion_tokens: 1 } }));
}).listen(Number(process.env.PORT), "127.0.0.1");
