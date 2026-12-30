import Link from "next/link";
import { DocPage } from "@/components/DocPage";
import { Results } from "@/components/Results";
import { Timeline } from "@/components/Timeline";
import { getGrades, getRun, summary } from "@/lib/data";
import { date, sentencesOf } from "@/lib/format";
import { type Lang, path, words } from "@/lib/lang";
import { CODE } from "@/lib/site";

const SYSTEMS = ["graph", "single"] as const;
const REPLAY = "ki-nutzung";

export function HowItWorks({ lang }: { lang: Lang }) {
  const t = words(lang);
  const day = summary.run_dates.map((d) => date(d, lang)).join(", ");
  const topics = summary.topics.length;
  const heldOut = summary.topics.filter((x) => x.held_out).length;
  const weak = summary.topics.flatMap(({ topic }) =>
    SYSTEMS.flatMap((system) => {
      const grades = getGrades(topic, system);
      return sentencesOf(getRun(topic, system).report)
        .filter((s) => s.kind === "fact" && grades[s.id]?.grade !== "supported")
        .map((s) => ({ topic, system, id: s.id, text: s.text, reason: grades[s.id]!.reason }));
    }),
  );
  return (
    <DocPage lang={lang} title={t("So funktioniert es", "How it works")}>
      <div>
        <h1>{t("So funktioniert es", "How it works")}</h1>
        <p className="lead">
          {t(
            "Ein Sprachmodell schreibt. Ob seine Zitate und Zahlen stimmen, entscheidet einfacher Code, und ob der Text taugt, entscheiden Sie.",
            "A language model writes. Plain code decides whether its quotes and numbers are right, and you decide whether the text is good.",
          )}
        </p>
        <ol className="plain">
          <li>{t("Belegt öffnet Ihre Seiten und liest nur den Text. Verbietet eine Seite das automatische Lesen oder bittet sie um Pausen, hält es sich daran.", "Belegt opens your pages and reads only the text. If a site forbids automatic reading or asks for pauses, it obeys.")}</li>
          <li>{t("Das Modell sucht auf jeder Seite Zitate zu Ihrer Frage. Der Code schlägt jedes Zitat im Text der Seite nach. Was dort nicht wörtlich steht, fällt weg.", "The model looks for quotes about your question on each page. Code looks up every quote in the text of the page. What is not there word for word is dropped.")}</li>
          <li>{t("Das Modell schreibt den Entwurf nur aus diesen Zitaten. Es kann keine eigenen Zitate oder Links hinzufügen.", "The model writes the draft from these quotes only. It cannot add quotes or links of its own.")}</li>
          <li>{t("Der Code prüft jeden Satz: Eine Tatsache braucht ein Zitat, und jede Zahl muss darin stehen. Nur Jahreszahlen dürfen an anderer Stelle der Seite stehen.", "Code checks every sentence: a fact needs a quote, and every number must be in it. Only years may stand elsewhere on the page.")}</li>
          <li>{t("Was durchfällt, darf das Modell einmal umschreiben. Was dann noch durchfällt, wird entfernt und aufgelistet.", "The model may rewrite what failed once. What fails again is removed and listed.")}</li>
          <li>{t("Sie vergleichen Sätze und Zitate und geben den Bericht frei.", "You compare sentences and quotes and release the report.")}</li>
        </ol>
        <h2>{t("Was die Zeichen in der Prüfung bedeuten", "What the marks in the checks mean")}</h2>
        <dl>
          <dt>{t("Belegt", "Supported")}</dt>
          <dd>{t("Jedes Zitat steht auf seiner Seite, und jede Zahl des Satzes steht in einem seiner Zitate.", "Every quote is on its page, and every number of the sentence is in one of its quotes.")}</dd>
          <dt>{t("Teilweise belegt", "Partly supported")}</dt>
          <dd>{t("Wie oben, aber eine Jahreszahl steht nur an anderer Stelle der Seite, oft in der Überschrift.", "As above, but a year stands only elsewhere on the page, often in the heading.")}</dd>
          <dt>{t("Einschätzung", "Assessment")}</dt>
          <dd>{t("Eine Folgerung der KI ohne Zahlen. Sie ist im Text als solche gekennzeichnet.", "A conclusion of the AI without numbers. The text labels it as such (“Einschätzung”).")}</dd>
          <dt>{t("Nicht belegt", "Not supported")}</dt>
          <dd>{t("Zitat oder Zahl ließ sich nicht finden. Der Satz steht nicht im Bericht, nur in der Liste.", "A quote or number was not found. The sentence is not in the report, only in the list.")}</dd>
        </dl>
        <h2>{t("Was die Prüfung nicht sieht", "What the check cannot see")}</h2>
        <ul className="plain">
          <li>{t("Ein Zitat belegt, dass eine Seite etwas sagt, nicht dass es stimmt.", "A quote proves that a page says something, not that it is true.")}</li>
          <li>{t("Ein Satz kann ein echtes Zitat falsch wiedergeben, etwa für die falsche Gruppe oder ohne ein wichtiges „derzeit“. Darum die Freigabe durch einen Menschen.", "A sentence can misstate a real quote, for example for the wrong group or without an important “currently”. That is why a person must release it.")}</li>
          <li>{t("Zahlen werden in deutscher Schreibweise gelesen. Auf englischen Seiten kann die Prüfung 1,234 falsch verstehen.", "Numbers are read in German notation. On English pages the check can misread 1,234.")}</li>
          <li>{t("PDFs, Bilder und Seiten, die ihren Text erst im Browser laden, werden nicht gelesen. Ihren Text können Sie einfügen.", "PDFs, images and pages that load their text in the browser are not read. You can paste their text.")}</li>
        </ul>
      </div>

      <section id="comparison">
        <h2>{t("Schreiben mehrere KI-Rollen besser als eine?", "Do several agents beat one?")}</h2>
        <p>
          {t(
            `Vor dieser App gab es eine Python-Fassung mit vier Rollen: planen, lesen, schreiben, gegenprüfen. Im Vergleich mit einem einzigen Aufruf waren ihre Sätze nicht besser belegt, und sie brauchte fast dreimal so viele Tokens. Deutlich mehr wichtige Tatsachen fand sie nur bei einer Frage mit langen Quellen. Darum nutzt die App den kurzen Weg und die Prüfung im Code. Die Messung vom ${day} lief mit ${summary.writer_models.join(", ")} in Python. Sie sagt nichts über die Qualität dieser Web-Fassung.`,
            `Before this app there was a Python version with four roles: plan, read, write, review. Compared with a single call its sentences were no better supported, and it used almost three times as many tokens. It covered clearly more key facts only on one question with long sources. So the app takes the short path plus the checks in code. The measurement of ${day} ran with ${summary.writer_models.join(", ")} in Python. It says nothing about the quality of this web version.`,
          )}
        </p>
        <Results lang={lang} systems={summary.totals.all} caption={t(`Alle ${topics} Fragen, je ein Durchgang`, `All ${topics} questions, one run each`)} />
        <Results lang={lang} systems={summary.totals.held_out} caption={t(`Nur die ${heldOut} Fragen, die beim Entwickeln nie benutzt wurden`, `Only the ${heldOut} questions never used during development`)} />
        <dl>
          <dt>{t("Tatsachen gestützt", "Facts supported")}</dt>
          <dd>{t(`Sätze, die ein größeres Modell (${summary.judge_models.join(", ")}) vollständig durch die Seiten gedeckt fand. Es wusste nicht, welches System sie schrieb. Kein Mensch hat seine Urteile geprüft.`, `Sentences that a larger model (${summary.judge_models.join(", ")}) found fully backed by the pages. It did not know which system wrote them. No person has checked its grades.`)}</dd>
          <dt>{t("Zitate auf der Seite", "Quotes on page")}</dt>
          <dd>{t("Zitate, die wörtlich im gespeicherten Text der Seite stehen.", "Quotes that appear word for word in the stored text of the page.")}</dd>
          <dt>{t("Checkliste erfüllt", "Checklist covered")}</dt>
          <dd>{t("Acht wichtige Tatsachen je Frage, vor den Durchgängen vom Entwickler notiert.", "Eight key facts per question, written down by the developer before the runs.")}</dd>
          <dt>Tokens</dt>
          <dd>{t("Verarbeitete Textstücke. Darin stecken etwa 600 je Aufruf, die nicht vom Text abhängen.", "Pieces of text processed. This includes about 600 per call that do not depend on the text.")}</dd>
        </dl>
        <p>
          {t(
            "Acht Fragen mit je einem Durchgang sind wenig. Die Seiten wurden von Hand gewählt, und Schreiber und Prüfer stammen vom selben Anbieter.",
            "Eight questions with one run each are few. The pages were picked by hand, and writer and judge come from the same vendor.",
          )}
        </p>
        <details>
          <summary>{t("Frage für Frage", "Question by question")}</summary>
          {summary.topics.map((x) => (
            <Results key={x.topic} lang={lang} systems={x.systems} caption={x.question} />
          ))}
        </details>
        <details className="removed">
          <summary>{t(`${weak.length} Tatsachen, die der Prüfer nicht voll anerkannte`, `${weak.length} facts the judge did not fully accept`)}</summary>
          <ul lang="de">
            {weak.map((w) => (
              <li key={`${w.system}-${w.topic}-${w.id}`}>
                <q>{w.text}</q>
                <span>{w.reason}</span>
              </li>
            ))}
          </ul>
        </details>
      </section>

      <section>
        <h2>{t("Ein Durchgang der Python-Fassung zum Nachspielen", "Replay a run of the Python version")}</h2>
        <p>
          {t(`Gespeichert am ${day}, Protokoll auf Englisch. `, `Saved on ${day}. `)}
          <Link href={path(lang, `/examples/study-${REPLAY}`)}>{t("Den Bericht dazu lesen", "Read its report")}</Link>
        </p>
        <Timeline lang={lang} events={getRun(REPLAY, "graph").events} />
      </section>

      <section>
        <h2>{t("Code", "Code")}</h2>
        <p>
          {t("Alles ist offen: die Web-App, die Python-Bibliothek, die Prompts und die Messungen. ", "Everything is open: the web app, the Python library, the prompts and the measurements. ")}
          <a href={CODE}>{t("Zum Quellcode", "See the source code")}</a>,{" "}
          <a href={`${CODE}/blob/main/docs/DECISIONS.md`}>{t("zu den Entscheidungen", "the decisions")}</a>.
        </p>
      </section>
    </DocPage>
  );
}
