import { createHash, createHmac } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test as base } from "@playwright/test";

const TEXT = `Erhebung zu Mietrobotern in Musterland, Stand 2026.
Im Jahr 2026 nutzten 37 % der Betriebe in Musterland gemietete Roboter.
Ein Jahr zuvor waren es 26 % der Betriebe in Musterland.
Von den großen Betrieben mieteten 73 % mindestens einen Roboter.
Bei den kleinen Betrieben lag der Anteil bei 33 % im selben Zeitraum.`;

/** Every test is its own visitor with its own daily allowance. */
const test = base.extend<{ visitor: void }>({
  visitor: [
    async ({ context }, use, info) => {
      const n = createHash("sha256").update(`${info.testId}${info.project.name}${Date.now()}`).digest();
      await context.setExtraHTTPHeaders({ "x-forwarded-for": `9.${n[0]}.${n[1]}.${n[2]}` });
      await use();
    },
    { auto: true },
  ],
});

/**
 * The server refuses local addresses, so pages under *.example cannot be served to it. This answers the
 * reading step in its place, sealed like the server does. Reading itself is tested in `tests/page.test.ts`.
 */
async function servePages(page: Page, pages: Record<string, { text?: string; wait?: number }>) {
  const seal = (kind: string, d: unknown) => {
    const body = Buffer.from(JSON.stringify({ d, e: Date.now() + 3_600_000 })).toString("base64url");
    return `${body}.${createHmac("sha256", "test-secret-for-the-browser-tests-only").update(`${kind}\n${body}`).digest("base64url")}`;
  };
  await page.route("**/api/run/step", async (route) => {
    const input = route.request().postDataJSON();
    const site = pages[input.url];
    if (input.action !== "read" || !site) return route.continue();
    if (site.wait && !input.ticket) return route.fulfill({ body: JSON.stringify({ type: "result", data: { status: "wait", seconds: site.wait, ticket: "t" } }) });
    const run = JSON.parse(Buffer.from(input.run.split(".")[0], "base64url").toString()).d.id;
    const text = site.text ?? TEXT;
    const info = { slot: input.slot, url: input.url, title: `Statistik ${new URL(input.url).hostname}`, publisher: "Amt für Statistik", fetched_at: new Date().toISOString(), origin: "web" };
    const token = seal("page", { ...info, run, hash: createHash("sha256").update(text).digest("base64url"), years: ["2026"] });
    await route.fulfill({ body: JSON.stringify({ type: "result", data: { status: "ok", page: info, token, text } }) });
  });
}

const A = "https://amt.example/roboter";
const B = "https://verband.example/umfrage";

const question = (page: Page) => page.getByRole("textbox", { name: "Ihre Frage zum deutschen Markt" });
const send = (page: Page) => page.getByRole("button", { name: "Bericht schreiben", exact: true });
const part = (page: Page, name: "Quellen" | "Bericht" | "Prüfung") => page.getByRole("region", { name: name === "Quellen" ? /^Quellen?$/ : name, exact: true });

/** On a narrow screen the three panels are tabs. */
async function show(page: Page, name: "Quellen" | "Bericht" | "Prüfung") {
  const tabs = page.getByRole("navigation", { name: "Bereiche" });
  if (await tabs.isVisible()) await tabs.getByRole("button", { name }).click();
}

async function add(page: Page, ...links: string[]) {
  await page.getByRole("button", { name: /^(Erste Quelle hinzufügen|Weitere Quelle)$/ }).click();
  await page.getByLabel("Links zu öffentlichen Seiten").fill(links.join("\n"));
  await page.getByRole("button", { name: "Hinzufügen", exact: true }).click();
}

async function ask(page: Page, text: string, ...links: string[]) {
  await add(page, ...links);
  await question(page).fill(text);
  await send(page).click();
}

const fits = async (page: Page) =>
  // Compared with the size of the test, because a phone browser widens its window to fit content that is too wide.
  expect(await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight])).toEqual([page.viewportSize()!.width, page.viewportSize()!.height]);
const accessible = async (page: Page) => expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);
const title = (page: Page) => page.getByRole("heading", { level: 2, name: "Testbericht über Mietroboter" });
const release = (page: Page) => page.getByRole("button", { name: "Bericht freigeben" });

test("from a question to a released report", async ({ page }) => {
  await servePages(page, { [A]: {}, [B]: { wait: 1 } });
  await page.goto("/");
  await expect(page.getByText("Heute sind noch 3 Berichte frei.")).toBeVisible();
  await ask(page, "Wie verbreitet sind Mietroboter langsam?", "amt.example/roboter", B);
  await expect(page.getByRole("button", { name: "Anhalten" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "Seiten lesen" })).toBeVisible();
  await fits(page);
  await accessible(page);

  // Sources and quotes appear while they are found, not at the end.
  await show(page, "Quellen");
  await expect(part(page, "Quellen").getByRole("button", { name: /^Statistik amt\.example/ })).toContainText("5 Zitate", { timeout: 15_000 });
  await show(page, "Prüfung");
  await expect(page.getByRole("heading", { name: /Zitate gefunden/ })).toBeVisible();
  await show(page, "Bericht");

  await expect(title(page)).toBeFocused({ timeout: 25_000 });
  await fits(page);
  await accessible(page);

  // A number in the text opens the source at the quoted passage.
  await page.getByRole("button", { name: /^Beleg 4: Statistik amt\.example/ }).click();
  const source = part(page, "Quellen");
  const passage = source.locator("mark[data-on]");
  await expect(passage).toHaveText("Von den großen Betrieben mieteten 73 % mindestens einen Roboter.");
  await expect(passage).toBeInViewport();
  await expect(passage).toBeFocused();
  await expect(source.getByRole("link", { name: "Stelle auf der Originalseite öffnen" })).toHaveAttribute("href", /^https:\/\/amt\.example\/roboter#:~:text=/);
  await accessible(page);
  await source.getByRole("button", { name: "Zum Bericht" }).click();
  await expect(page.getByRole("button", { name: /^Beleg 4: Statistik amt\.example/ })).toBeFocused();

  // The invented growth figure never reaches the report, also not after its second try.
  await show(page, "Prüfung");
  const checks = part(page, "Prüfung");
  await expect(checks.getByRole("button", { name: /^Nicht belegt ?1$/ })).toBeVisible();
  await expect(checks.getByText("Die Zahl 98 steht nicht im Zitat.")).toBeVisible();
  await expect(part(page, "Bericht").getByText("98 Prozent")).toHaveCount(0);
  await checks.getByRole("button", { name: /^Von den großen Betrieben/, expanded: false }).first().click();
  await expect(checks.getByRole("list", { name: "Zitate zu diesem Satz" })).toContainText("mieteten 73 % mindestens einen Roboter");

  const line = checks.getByRole("listitem").filter({ hasText: "Ein Jahr zuvor" }).first();
  await line.getByRole("button", { name: "Aus dem Bericht nehmen" }).click();
  await expect(line.getByRole("button", { name: "Wieder aufnehmen" })).toBeVisible();
  await fits(page);
  await accessible(page);

  await page.reload();
  await show(page, "Prüfung");
  await expect(line.getByRole("button", { name: "Wieder aufnehmen" })).toBeVisible();

  // Nothing leaves the app before the release: the tile asks for it first, then does its work.
  let downloads = 0;
  page.on("download", () => downloads++);
  const tile = checks.getByRole("button", { name: /^Als Markdown/ });
  await tile.click();
  const dialog = page.getByRole("dialog", { name: "Bericht freigeben" });
  await expect(dialog).toBeVisible();
  await accessible(page);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  expect(downloads).toBe(0);
  await tile.click();
  await dialog.getByLabel("Ihr Name im Bericht (freiwillig)").fill("Erika Muster");
  const download = page.waitForEvent("download");
  await dialog.getByRole("button", { name: "Freigeben", exact: true }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("testbericht-ueber-mietroboter.md");
  const text = await (await import("node:fs/promises")).readFile((await file.path())!, "utf-8");
  expect(text).toContain("37 %");
  expect(text).toContain("von Erika Muster");
  // Both pages carry the same sentence. One of the two was taken out.
  expect(text.split("Ein Jahr zuvor waren es 26 % der Betriebe in Musterland.[^")).toHaveLength(2);
  expect(text).not.toMatch(/9[89] Prozent/);

  await show(page, "Bericht");
  await expect(part(page, "Bericht").getByText(/Sätze · freigegeben am .* von Erika Muster/)).toBeVisible();
  await fits(page);
  await accessible(page);
  // The printer gets the report and nothing of the app.
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("heading", { level: 2, name: "Belege" })).toBeVisible();
  await expect(page.locator(".composer")).toBeHidden();
  await page.emulateMedia({ media: "screen" });

  await show(page, "Prüfung");
  await page.getByRole("button", { name: "Wieder bearbeiten" }).click();
  await expect(release(page)).toBeVisible();
  await show(page, "Bericht");
  await expect(title(page)).toBeVisible();

  // The next report does not overwrite this one. Deleting removes both.
  await page.getByRole("button", { name: "Neuer Bericht" }).click();
  await expect(question(page)).toHaveValue("");
  await page.getByRole("link", { name: "Berichte", exact: true }).click();
  await page.getByRole("button", { name: /^Testbericht über Mietroboter/ }).click();
  await expect(title(page)).toBeVisible();
  await page.getByRole("button", { name: "Einstellungen und mehr" }).click();
  await page.getByRole("menuitem", { name: "Alle eigenen Berichte löschen" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Alle löschen" }).click();
  await expect(question(page)).toHaveValue("");
  await page.reload();
  await expect(page.getByRole("heading", { name: "Marktbericht mit Belegen" })).toBeVisible();
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain("Mietroboter");
});

test("an unreadable page says why, and its pasted text is marked", async ({ page }) => {
  await page.goto("/");
  await ask(page, "Wie verbreitet sind Mietroboter?", "https://10.0.0.5/intern");
  await expect(page.getByText("Sie sind dran")).toBeVisible();
  await expect(part(page, "Bericht").getByText(/nicht öffentlich erreichbar oder nicht erlaubt/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Ohne diese Seite weiter" })).toHaveCount(0);
  await fits(page);
  await accessible(page);
  const box = page.getByLabel("Seite selbst öffnen und den Text hier einfügen");
  await box.fill("zu kurz");
  await page.getByRole("button", { name: "Text verwenden" }).click();
  await expect(page.getByText("Fügen Sie mindestens 200 Zeichen ein.")).toBeVisible();
  await expect(box).toHaveValue("zu kurz");
  await box.fill(TEXT);
  await page.getByRole("button", { name: "Text verwenden" }).click();
  await expect(title(page)).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: /^Beleg 1:/ }).first().click();
  await expect(page.getByText("von Ihnen eingefügt, nicht online geprüft").first()).toBeVisible();
  await show(page, "Prüfung");
  const download = page.waitForEvent("download");
  await part(page, "Prüfung").getByRole("button", { name: /^Als Webseite/ }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Freigeben", exact: true }).click();
  const html = await (await import("node:fs/promises")).readFile((await (await download).path())!, "utf-8");
  expect(html).toContain("Text vom Nutzer eingefügt, nicht online geprüft");
});

test("copied text can be a source from the start", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Erste Quelle hinzufügen" }).click();
  await page.getByRole("tab", { name: "Kopierter Text" }).click();
  await page.getByLabel("Adresse der Seite, von der der Text stammt").fill("amt.example/roboter");
  await page.getByLabel("Text", { exact: true }).fill("zu kurz");
  await page.getByRole("button", { name: "Hinzufügen", exact: true }).click();
  await expect(page.getByText("Fügen Sie mindestens 200 Zeichen ein.")).toBeVisible();
  await accessible(page);
  await page.getByLabel("Text", { exact: true }).fill(TEXT);
  await page.getByRole("button", { name: "Hinzufügen", exact: true }).click();
  await question(page).fill("Wie verbreitet sind Mietroboter?");
  await send(page).click();
  await expect(title(page)).toBeVisible({ timeout: 15_000 });
  await show(page, "Quellen");
  await expect(part(page, "Quellen").getByText("5 Zitate · eingefügt")).toBeVisible();
});

test("mistakes are named at the field and keep the text", async ({ page }) => {
  await page.goto("/");
  await question(page).fill("Kurz");
  await send(page).click();
  await expect(page.getByText("mindestens 10 Zeichen")).toBeVisible();
  await expect(question(page)).toBeFocused();
  // A question without a source leads to the box for sources.
  await question(page).fill("Wie verbreitet sind Mietroboter?");
  await send(page).click();
  await expect(page.getByRole("dialog").getByText("Fügen Sie zuerst eine Quelle hinzu.")).toBeVisible();
  const links = page.getByLabel("Links zu öffentlichen Seiten");
  await links.fill("kein link");
  await page.getByRole("button", { name: "Hinzufügen", exact: true }).click();
  await expect(page.getByText("Geben Sie eine vollständige Adresse an")).toBeVisible();
  await expect(links).toHaveValue("kein link");
  await expect(links).toBeFocused();
  await fits(page);
  await accessible(page);
  await links.fill(A);
  await page.getByRole("button", { name: "Hinzufügen", exact: true }).click();
  await expect(question(page)).toHaveValue("Wie verbreitet sind Mietroboter?");
  await question(page).fill("x".repeat(5000));
  await send(page).click();
  await expect(page.getByText("Kürzen Sie die Frage auf 300 Zeichen.")).toBeVisible();
  await fits(page);
  await expect(page.getByText("Heute sind noch 3 Berichte frei.")).toBeVisible();
});

test("only three ticked sources go into a report", async ({ page }) => {
  await page.goto("/");
  await add(page, A, B, "https://c.example/1", "https://d.example/2");
  await show(page, "Quellen");
  const boxes = part(page, "Quellen").getByRole("checkbox");
  await expect(boxes).toHaveCount(4);
  expect(await boxes.evaluateAll((all) => all.map((b) => [(b as HTMLInputElement).checked, (b as HTMLInputElement).disabled]))).toEqual([[true, false], [true, false], [true, false], [false, true]]);
  await boxes.first().uncheck();
  await boxes.last().check();
  await expect(part(page, "Quellen").getByText("3 von höchstens 3 ausgewählt")).toBeVisible();
  await part(page, "Quellen").getByRole("button", { name: /^Mehr zu roboter/ }).click();
  await page.getByRole("menuitem", { name: "Aus der Liste entfernen" }).click();
  await expect(boxes).toHaveCount(3);
});

test("stop, reload and continue; a double click counts once", async ({ page }) => {
  await servePages(page, { [A]: {} });
  await page.goto("/");
  await add(page, A);
  await question(page).fill("Wie verbreitet sind Mietroboter langsam?");
  await send(page).dblclick();
  await expect(page.locator(".steps [aria-current=step]")).toContainText("Zitate suchen");
  // Stop ignores the first moment after the start, because of the double click.
  await page.waitForTimeout(700);
  await page.getByRole("button", { name: "Anhalten" }).click();
  await expect(page.getByText("Angehalten")).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Weitermachen" }).click();
  // Another page of the app does not stop the run, and the back button returns to it.
  await page.getByRole("link", { name: "Berichte", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Berichte" })).toBeVisible();
  await page.goBack();
  await expect(title(page)).toBeVisible({ timeout: 20_000 });
  expect((await (await page.request.get("/api/live")).json()).quota.remaining).toBe(2);
});

test("a failed step can be tried again without losing the pages", async ({ page }, info) => {
  await servePages(page, { [A]: {} });
  await page.goto("/");
  await ask(page, `Wie verbreitet sind Mietroboter? Störung ${info.project.name} ${Date.now()}`, A);
  for (let i = 0; i < 3; i++) {
    await expect(page.getByText("Der KI-Dienst hat nicht geantwortet.")).toBeVisible({ timeout: 15_000 });
    if (i === 0) await accessible(page);
    if (i === 2) await page.getByRole("button", { name: "Ohne Nachbesserung weiter" }).click();
    else await page.getByRole("button", { name: "Diesen Schritt wiederholen" }).click();
    if (i < 2) await expect(page.getByRole("button", { name: "Anhalten" })).toBeVisible();
  }
  await expect(title(page)).toBeVisible();
});

test("nothing about the question means no report", async ({ page }) => {
  await servePages(page, { [A]: {} });
  await page.goto("/");
  await ask(page, "Was ist hier leer geblieben?", A);
  await expect(page.getByRole("heading", { name: "Daraus wird kein Bericht" })).toBeFocused({ timeout: 15_000 });
  await accessible(page);
  await page.getByRole("button", { name: "Frage oder Quellen ändern" }).click();
  await expect(question(page)).toHaveValue("Was ist hier leer geblieben?");
});

test("the limit is reached", async ({ page }) => {
  for (let i = 0; i < 3; i++) await page.request.post("/api/run/start", { data: { question: "Wie viele Mietroboter gibt es?" } });
  await page.goto("/");
  await expect(page.getByText("Ihre Berichte für heute sind aufgebraucht.")).toBeVisible();
  await ask(page, "Wie verbreitet sind Mietroboter?", A);
  await expect(page.getByRole("alert").filter({ hasText: "aufgebraucht" })).toBeVisible();
  await page.getByRole("button", { name: "Frage oder Quellen ändern" }).click();
  await expect(question(page)).toHaveValue("Wie verbreitet sind Mietroboter?");
  await show(page, "Quellen");
  await expect(part(page, "Quellen").getByRole("checkbox", { name: /roboter$/ })).toBeChecked();
});

test("live reports are off, saved ones still open", async ({ page, baseURL }) => {
  await page.goto(baseURL!.replace(/\d+$/, (p) => String(Number(p) + 2)));
  await expect(page.getByText("Neue Berichte sind gerade ausgeschaltet.")).toBeVisible();
  await page.getByRole("link", { name: /^Glasfaserausbau in Deutschland/ }).click();
  await expect(page.getByText("Beispiel", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^Beleg 1:/ }).first().click();
  await expect(page.locator("mark[data-on]").first()).toBeVisible();
  await expect(page.getByText("Hier liegen nur die zitierten Stellen.")).toBeVisible();
  await accessible(page);
});

test("a prepared question brings its sources", async ({ page }) => {
  await page.goto("/en");
  await page.getByRole("list", { name: "Prepared questions with sources" }).getByRole("button", { name: /E-Rechnungen/ }).click();
  await expect(page.getByRole("textbox", { name: "Your question about the German market" })).toHaveValue(/E-Rechnungen/);
  const tabs = page.getByRole("navigation", { name: "Panels" });
  if (await tabs.isVisible()) await tabs.getByRole("button", { name: "Sources" }).click();
  await expect(page.getByRole("checkbox", { name: /die neue erechnung/ })).toBeChecked();
});

test("panels fold to strips and open again", async ({ page, isMobile }) => {
  test.skip(isMobile, "there are tabs instead");
  await page.goto("/examples/study-solar");
  await page.getByRole("button", { name: "Prüfung einklappen" }).click();
  await expect(page.getByRole("heading", { name: "Prüfung" })).toBeHidden();
  await accessible(page);
  await page.getByRole("button", { name: /^Teilweise belegt: \d+$/ }).click();
  await expect(page.getByRole("heading", { name: "Prüfung" })).toBeVisible();
  // With less room only one side is open.
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.getByRole("button", { name: "Quellen ausklappen" }).click();
  await expect(page.getByRole("heading", { name: "Quellen", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Prüfung" })).toBeHidden();
  await fits(page);
});

test("the chosen appearance and the language stay", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  const ground = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const light = await ground();
  await page.getByRole("button", { name: "Einstellungen und mehr" }).click();
  expect((await new AxeBuilder({ page }).include("[role=menu]").analyze()).violations.map((v) => v.id)).toEqual([]);
  await page.getByRole("menuitemradio", { name: "Dunkel" }).click();
  expect(await ground()).not.toBe(light);
  await page.reload();
  expect(await ground()).not.toBe(light);
  await page.getByRole("button", { name: "Einstellungen und mehr" }).click();
  await page.getByRole("menuitem", { name: "English" }).click();
  await expect(page).toHaveURL(/\/en$/);
  await expect(page.getByRole("heading", { name: "Market report with quotes" })).toBeVisible();
});

for (const path of ["/", "/examples", "/examples/glasfaser", "/examples/study-solar", "/how-it-works", "/privacy", "/en", "/en/examples", "/en/how-it-works", "/en/privacy", "/nicht-da"])
  for (const colorScheme of ["light", "dark"] as const)
    test(`${path} is accessible and fits, ${colorScheme}`, async ({ page }) => {
      await page.emulateMedia({ colorScheme });
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(page.locator("html")).toHaveAttribute("lang", path.startsWith("/en") ? "en" : "de");
      await fits(page);
      await accessible(page);
    });

test("old addresses still lead somewhere", async ({ page }) => {
  await page.goto("/reports/solar/");
  await expect(page).toHaveURL(/\/en\/examples\/study-solar$/);
});
