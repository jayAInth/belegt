"use client";
import { ArrowUp, Square } from "lucide-react";
import Link from "next/link";
import { type FormEvent, type KeyboardEvent, useState } from "react";
import { PER_LIST } from "@/lib/desk/links";
import { errorText } from "@/lib/desk/messages";
import { desk, type Form, useDesk } from "@/lib/desk/store";
import questions from "@/examples/questions.json";
import { type Lang, path, words } from "@/lib/lang";
import { IconButton } from "./ui";

type Props = {
  lang: Lang;
  form: Form;
  ticked: number;
  busy: boolean;
  /** There is a report or a run already, so the next question makes a new one. */
  started: boolean;
  onForm: (form: Form) => void;
  onAsk: (form: Form) => void;
  onNoSource: (code: string) => void;
};

/** The box for the question. It stays at the bottom of the middle panel. */
export function Composer({ lang, form, ticked, busy, started, onForm, onAsk, onNoSource }: Props) {
  const t = words(lang);
  const [problem, setProblem] = useState<string>();
  const change = (next: Partial<Form>) => {
    onForm({ ...form, ...next });
    setProblem(undefined);
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (busy) return;
    const question = form.question.trim();
    // The same rules as on the server, so that a mistake shows before a report is counted.
    const code = question.length < 10 ? "question_short" : question.length > 300 ? "question_long" : !form.sources.length ? "no_source" : !ticked ? "none_ticked" : undefined;
    setProblem(code);
    if (!code) return onAsk({ ...form, question });
    if (code === "no_source") onNoSource(code);
    else document.getElementById("question")?.focus();
  };
  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && matchMedia("(hover: hover)").matches) {
      e.preventDefault();
      e.currentTarget.form?.requestSubmit();
    }
  };

  return (
    <div className="dock">
      <form className="composer" onSubmit={submit} noValidate data-bad={problem ? true : undefined}>
        {problem && (
          <p className="failure" id="question-problem" role="alert">
            {errorText(lang, problem)}
          </p>
        )}
        <div className="composer-line">
          <textarea
            id="question"
            rows={1}
            aria-label={t("Ihre Frage zum deutschen Markt", "Your question about the German market")}
            placeholder={busy ? t("Der Bericht wird geschrieben", "The report is being written") : started ? t("Nächste Frage stellen", "Ask the next question") : t("Frage zum deutschen Markt", "Ask about the German market")}
            value={form.question}
            disabled={busy}
            onChange={(e) => change({ question: e.target.value })}
            onKeyDown={onKeyDown}
            aria-invalid={Boolean(problem) || undefined}
            aria-describedby={problem ? "question-problem" : undefined}
          />
          <span className="source-count" data-none={!ticked || undefined}>{ticked === 1 ? t("1 Quelle", "1 source") : t(`${ticked} Quellen`, `${ticked} sources`)}</span>
          {busy ? (
            <IconButton className="send" label={t("Anhalten", "Stop")} side="top" onClick={desk.stop}>
              <Square />
            </IconButton>
          ) : (
            <IconButton type="submit" className="send" label={t("Bericht schreiben", "Write report")} side="top">
              <ArrowUp />
            </IconButton>
          )}
        </div>
        {!started && !form.question && (
          <ul className="suggestions" aria-label={t("Vorbereitete Fragen mit Quellen", "Prepared questions with sources")}>
            {questions.map((q) => (
              <li key={q.id}>
                <button
                  type="button"
                  lang="de"
                  onClick={() => {
                    const others = form.sources.filter((s) => !q.links.includes(s.url)).map((s) => ({ ...s, on: false }));
                    change({ question: q.question, sources: [...q.links.map((url) => ({ url, on: true })), ...others].slice(0, PER_LIST) });
                    document.getElementById("question")?.focus();
                  }}
                >
                  {q.question}
                </button>
              </li>
            ))}
          </ul>
        )}
      </form>
      <p className="fineprint">
        <LiveNote lang={lang} />{" "}
        {t("Frage und Seitentexte gehen an einen KI-Dienst. Wir speichern sie nicht. Bitte keine persönlichen oder vertraulichen Daten eingeben.", "Your question and the page texts go to an AI service. We do not store them. Do not enter personal or confidential data.")}{" "}
        <Link href={path(lang, "/privacy")}>{t("Datenschutz", "Privacy")}</Link>
      </p>
    </div>
  );
}

function LiveNote({ lang }: { lang: Lang }) {
  const t = words(lang);
  const { live } = useDesk();
  if (!live) return null;
  const code = !live.ready ? (live.code ?? "not_configured") : live.quota?.remaining === 0 ? "limit_visitor" : undefined;
  if (code) return <strong className="warn">{errorText(lang, code)}</strong>;
  const n = live.quota?.remaining;
  if (n === undefined) return null;
  return <span>{n === 1 ? t("Heute ist noch 1 Bericht frei.", "1 free report left today.") : t(`Heute sind noch ${n} Berichte frei.`, `${n} free reports left today.`)}</span>;
}
