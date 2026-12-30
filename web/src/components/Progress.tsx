"use client";
import { Circle, CircleCheck, LoaderCircle, TriangleAlert } from "lucide-react";
import { type FormEvent, useState } from "react";
import { host, isWebAddress } from "@/lib/desk/links";
import { errorText, reasonText } from "@/lib/desk/messages";
import { type Activity, type Job, type Sheet, undecided } from "@/lib/desk/run";
import { desk } from "@/lib/desk/store";
import { type Lang, words } from "@/lib/lang";
import { Pause } from "./SourceList";

/** The run in the middle panel: what is done, what is going on, and what needs a decision. */
export function Progress({ lang, job, activity, error }: { lang: Lang; job: Job; activity?: Activity; error?: string }) {
  const t = words(lang);
  const { sheets, draft, question } = job;
  const running = Boolean(activity);
  const read = sheets.filter((s) => s.page || s.failed).length;
  const searched = sheets.filter((s) => s.found).length;
  const readable = sheets.filter((s) => s.page).length;
  const waiting = !running && !error ? undecided(job) : [];
  const failed = draft?.report.removed.length ?? 0;
  const again = activity && "again" in activity && activity.again;
  const over = error === "run_expired" || error === "run_used_up";

  const steps = [
    { id: "read", text: t("Seiten lesen", "Read the pages"), count: `${read}/${sheets.length}`, done: read === sheets.length, now: ["start", "read", "pause"].includes(activity?.kind ?? "") },
    { id: "extract", text: t("Zitate suchen", "Find quotes"), count: readable ? `${searched}/${readable}` : "", done: readable > 0 && searched === readable && read === sheets.length, now: activity?.kind === "extract" },
    { id: "write", text: t("Entwurf schreiben und jeden Satz prüfen", "Write the draft and check every sentence"), count: "", done: Boolean(draft), now: activity?.kind === "write" },
    ...(failed ? [{ id: "repair", text: failed === 1 ? t("1 Satz nachbessern", "Correct 1 sentence") : t(`${failed} Sätze nachbessern`, `Correct ${failed} sentences`), count: "", done: false, now: activity?.kind === "repair" }] : []),
  ];

  return (
    <div className="column">
      <h2 id="desk-heading" className="bubble" tabIndex={-1} lang="de">
        {question}
      </h2>
      <p className="state-line">
        {running
          ? t("In Arbeit. Das dauert meist ein bis zwei Minuten.", "In progress. This usually takes one to two minutes.")
          : waiting.length
            ? t("Sie sind dran", "Your turn")
            : error
              ? t("Unterbrochen", "Interrupted")
              : t("Angehalten", "Stopped")}
      </p>
      <ol className="steps">
        {steps.map((s) => (
          <li key={s.id} data-state={s.done ? "done" : s.now ? "now" : "open"} aria-current={s.now ? "step" : undefined}>
            {s.done ? <CircleCheck className="tone-supported" aria-hidden /> : s.now ? <LoaderCircle className="spin" aria-hidden /> : <Circle aria-hidden />}
            <span>{s.text}</span>
            <span className="meta">
              {s.now && activity?.kind === "pause" && <><Pause lang={lang} until={activity.until} /> · </>}
              {s.count} {s.done ? t("fertig", "done") : s.now ? (again ? t("zweiter Versuch", "second try") : t("läuft", "running")) : ""}
            </span>
          </li>
        ))}
      </ol>
      <p className="visually-hidden" role="status">
        {steps.find((s) => s.now)?.text}
      </p>

      {running && (
        <div className="skeleton" aria-hidden>
          <i />
          <i />
          <i />
          <i />
        </div>
      )}
      {waiting.map((s) => (
        <DecideOn key={s.slot} lang={lang} sheet={s} alone={!sheets.some((o) => o !== s && o.page)} />
      ))}
      {error && (
        <p className="message bad" role="alert">
          <TriangleAlert aria-hidden />
          <span>
            {errorText(lang, error)} {!over && !error.startsWith("limit") && error !== "not_configured" && t("Alles bis hierhin ist noch da.", "Everything so far is still here.")}
          </span>
        </p>
      )}
      {!running && (
        <div className="actions">
          {!waiting.length && (
            <button type="button" className="pill primary" onClick={over ? desk.again : desk.resume}>
              {over ? t("Neu starten", "Start again") : error ? t("Diesen Schritt wiederholen", "Try this step again") : t("Weitermachen", "Continue")}
            </button>
          )}
          {error && draft?.enough && (
            <button type="button" className="pill" onClick={desk.withoutRepair}>
              {t("Ohne Nachbesserung weiter", "Go on without corrections")}
            </button>
          )}
          <button type="button" className="pill" onClick={desk.edit}>
            {t("Frage oder Quellen ändern", "Change question or sources")}
          </button>
        </div>
      )}
    </div>
  );
}

function DecideOn({ lang, sheet, alone }: { lang: Lang; sheet: Sheet; alone: boolean }) {
  const t = words(lang);
  const [mode, setMode] = useState<"paste" | "link">("paste");
  const [text, setText] = useState("");
  const [url, setUrl] = useState(sheet.url);
  const [problem, setProblem] = useState<string>();
  const [busy, setBusy] = useState(false);
  const id = `${mode}-${sheet.slot}`;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setProblem(undefined);
    if (mode === "link") {
      if (isWebAddress(url.trim())) return desk.replace(sheet.slot, url.trim());
      return setProblem("bad_url");
    }
    if (text.trim().length < 200) return setProblem("paste_short");
    if (text.length > 60_000) return setProblem("paste_long");
    setBusy(true);
    setProblem(await desk.paste(sheet.slot, sheet.url, text));
    setBusy(false);
  };
  const about = { "aria-invalid": Boolean(problem) || undefined, "aria-describedby": problem ? `${id}-problem` : undefined };

  return (
    <form className="decide" onSubmit={submit} noValidate>
      <p className="message">
        <TriangleAlert className="tone-failed" aria-hidden />
        <span>
          <strong>{t(`${host(sheet.url)} wurde nicht gelesen.`, `${host(sheet.url)} was not read.`)}</strong> {reasonText(lang, sheet.failed!)}{" "}
          <a href={sheet.url} target="_blank" rel="noreferrer">
            {t("Seite öffnen", "Open page")}
          </a>
        </span>
      </p>
      {mode === "paste" ? (
        <>
          <label htmlFor={id}>{t("Seite selbst öffnen und den Text hier einfügen", "Open the page yourself and paste its text here")}</label>
          <textarea id={id} rows={4} value={text} onChange={(e) => setText(e.target.value)} {...about} />
        </>
      ) : (
        <>
          <label htmlFor={id}>{t("Anderer Link", "Another link")}</label>
          <input id={id} type="url" value={url} onChange={(e) => setUrl(e.target.value)} {...about} />
        </>
      )}
      {problem && (
        <p className="failure" id={`${id}-problem`} role="alert">
          {errorText(lang, problem)}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="pill primary" disabled={busy}>
          {mode === "paste" ? t("Text verwenden", "Use this text") : t("Link lesen", "Read link")}
        </button>
        <button type="button" className="pill" onClick={() => (setMode(mode === "paste" ? "link" : "paste"), setProblem(undefined))}>
          {mode === "paste" ? t("Anderen Link angeben", "Give another link") : t("Text einfügen", "Paste text")}
        </button>
        {!alone && (
          <button type="button" className="pill" onClick={() => desk.skip(sheet.slot, sheet.failed!)}>
            {t("Ohne diese Seite weiter", "Go on without this page")}
          </button>
        )}
      </div>
    </form>
  );
}
