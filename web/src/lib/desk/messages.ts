import type { Reason } from "../web/problem";
import type { Lang } from "../lang";

type Pair = readonly [de: string, en: string];

/** Why a page could not be read, and what to do about it. */
const REASONS: Record<Reason, Pair> = {
  bad_url: ["Das ist keine gültige Webadresse.", "This is not a valid web address."],
  blocked_address: ["Diese Adresse ist nicht öffentlich erreichbar oder nicht erlaubt.", "This address is not public or not allowed."],
  robots_disallowed: ["Die Seite erlaubt kein automatisches Lesen (robots.txt).", "The site does not allow automatic reading (robots.txt)."],
  robots_unavailable: ["Die Regeln der Seite für automatisches Lesen (robots.txt) sind nicht erreichbar. Dann lesen wir sie nicht.", "The site's rules for automatic reading (robots.txt) cannot be loaded, so we do not read it."],
  crawl_delay: ["Die Seite verlangt sehr lange Pausen zwischen zwei Abrufen. So lange können wir nicht warten.", "The site asks for very long pauses between two requests. We cannot wait that long."],
  login: ["Die Seite verlangt eine Anmeldung oder lehnt den Abruf ab.", "The page asks for a login or refuses the request."],
  http_error: ["Die Seite meldet einen Fehler.", "The page reports an error."],
  not_found: ["Unter dieser Adresse gibt es keine Seite. Prüfen Sie den Link.", "There is no page at this address. Check the link."],
  pdf: ["Der Link führt zu einem PDF. PDFs lesen wir hier nicht.", "The link leads to a PDF. PDFs are not read here."],
  unsupported_type: ["Hinter dem Link steht keine lesbare Textseite.", "There is no readable text page behind this link."],
  too_large: ["Die Seite ist zu groß.", "The page is too large."],
  timeout: ["Die Seite hat zu lange nicht geantwortet.", "The page took too long to answer."],
  network_error: ["Die Seite ist nicht erreichbar. Prüfen Sie die Schreibweise.", "The page cannot be reached. Check the spelling."],
  too_many_redirects: ["Die Seite leitet im Kreis weiter.", "The page keeps redirecting."],
  needs_script: ["Die Seite zeigt ihren Text erst im Browser. Wir sehen nur eine leere Seite.", "The page shows its text only in a browser. We see an empty page."],
  no_text: ["Auf der Seite steht kaum Text.", "There is hardly any text on the page."],
};

const ERRORS: Record<string, Pair> = {
  question_short: ["Schreiben Sie eine ganze Frage, mindestens 10 Zeichen.", "Write a full question, at least 10 characters."],
  question_long: ["Kürzen Sie die Frage auf 300 Zeichen.", "Shorten the question to 300 characters."],
  no_link: ["Geben Sie mindestens einen Link an.", "Enter at least one link."],
  no_source: ["Fügen Sie zuerst eine Quelle hinzu.", "Add a source first."],
  none_ticked: ["Wählen Sie links mindestens eine Quelle aus.", "Select at least one source on the left."],
  too_many: ["Die Liste fasst 10 Quellen. Entfernen Sie zuerst eine.", "The list holds 10 sources. Remove one first."],
  bad_url: ["Geben Sie eine vollständige Adresse an, zum Beispiel https://www.beispiel.de/seite.", "Enter a full address, for example https://www.example.de/page."],
  same_link: ["Dieser Link steht schon in der Liste.", "This link is already in the list."],
  paste_short: ["Das ist zu wenig Text. Fügen Sie mindestens 200 Zeichen ein.", "That is too little text. Paste at least 200 characters."],
  paste_long: ["Das ist zu viel Text. Kürzen Sie auf 60.000 Zeichen.", "That is too much text. Shorten it to 60,000 characters."],
  run_expired: ["Dieser Durchgang ist älter als eine Stunde und abgelaufen. Starten Sie ihn neu, Ihre Angaben bleiben stehen.", "This run is more than an hour old and has expired. Start it again, your entries are kept."],
  run_used_up: ["Für diesen Durchgang sind keine weiteren Versuche übrig. Starten Sie ihn neu, Ihre Angaben bleiben stehen.", "This run has no tries left. Start it again, your entries are kept."],
  not_configured: ["Neue Berichte sind gerade ausgeschaltet. Die fertigen Beispiele können Sie weiter öffnen.", "New reports are switched off right now. You can still open the finished examples."],
  limit_visitor: ["Ihre Berichte für heute sind aufgebraucht. Morgen geht es weiter. Die fertigen Beispiele können Sie weiter öffnen.", "You have used your reports for today. Come back tomorrow. You can still open the finished examples."],
  limit_global: ["Für heute sind alle freien Berichte vergeben. Morgen geht es weiter. Die fertigen Beispiele können Sie weiter öffnen.", "All free reports for today are used. Come back tomorrow. You can still open the finished examples."],
  limit_unavailable: ["Neue Berichte sind kurz nicht möglich, weil der Zähler nicht antwortet. Versuchen Sie es in einigen Minuten noch einmal.", "New reports are paused because the counter does not answer. Try again in a few minutes."],
  too_large: ["Das ist mehr Text, als wir verarbeiten können. Kürzen Sie ihn.", "That is more text than we can handle. Shorten it."],
  forbidden: ["Die Anfrage passt nicht zu diesem Durchgang. Laden Sie die Seite neu.", "The request does not fit this run. Reload the page."],
  model_busy: ["Der KI-Dienst ist gerade überlastet. Versuchen Sie es in einer Minute noch einmal.", "The AI service is busy. Try again in a minute."],
  model_failed: ["Der KI-Dienst hat nicht geantwortet.", "The AI service did not answer."],
  bad_answer: ["Die Antwort des KI-Dienstes war nicht lesbar.", "The answer of the AI service could not be read."],
  timeout: ["Dieser Schritt hat zu lange gedauert.", "This step took too long."],
  network: ["Keine Verbindung. Prüfen Sie Ihr Internet.", "No connection. Check your internet."],
  internal: ["Bei uns ist etwas schiefgegangen.", "Something went wrong on our side."],
};

const pick = (lang: Lang, pair: Pair) => pair[lang === "de" ? 0 : 1];
export const reasonText = (lang: Lang, reason: Reason) => pick(lang, REASONS[reason]);
export const errorText = (lang: Lang, code: string) => pick(lang, ERRORS[code] ?? ERRORS.internal!);
export const isKnownError = (code: string) => code in ERRORS;

/** The checks report problems in fixed English phrases, live and in the saved Python runs. */
export function problemText(lang: Lang, problem: string): string {
  const number = /^number (.+) is not in the cited quote$/.exec(problem)?.[1];
  if (number) {
    const shown = number.replace(".", lang === "de" ? "," : ".");
    return pick(lang, [`Die Zahl ${shown} steht nicht im Zitat.`, `The number ${shown} is not in the quote.`]);
  }
  if (problem.startsWith("quote not found")) return pick(lang, ["Das Zitat steht so nicht auf der Seite.", "The quote is not on the page in this form."]);
  if (problem === "no citation") return pick(lang, ["Zu diesem Satz gibt es kein Zitat.", "There is no quote for this sentence."]);
  if (problem === "assessment contains a number") return pick(lang, ["Eine Einschätzung darf keine Zahl enthalten.", "An assessment may not contain a number."]);
  return problem.replace(/^reviewer: /, pick(lang, ["Gegenprüfung: ", "Second check: "]));
}
