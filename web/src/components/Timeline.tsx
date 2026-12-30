"use client";

import { useEffect, useState } from "react";
import { count } from "@/lib/format";
import { type Lang, words } from "@/lib/lang";
import { problemText } from "@/lib/desk/messages";
import type { RunEvent } from "@/lib/types";

type Step = RunEvent & { calls: number; tokens: number };
type Failed = { text: string; problems: string[] };

/** A model call and the log line about its outcome are one step for the reader. */
function toSteps(events: RunEvent[]): Step[] {
  const steps: Step[] = [];
  const open = new Map<string, RunEvent[]>();
  for (const e of events) {
    const key = `${e.agent}/${e.step}`;
    if (e.model_calls > 0) {
      open.set(key, [...(open.get(key) ?? []), e]);
      continue;
    }
    const call = open.get(key)?.shift();
    steps.push({
      ...e,
      seq: steps.length + 1,
      calls: call?.model_calls ?? 0,
      tokens: call ? call.input_tokens + call.output_tokens : 0,
    });
  }
  return steps;
}

/** The log of a saved run, step by step. Its entries were written in English. */
export function Timeline({ lang, events }: { lang: Lang; events: RunEvent[] }) {
  const t = words(lang);
  const steps = toSteps(events);
  const [shown, setShown] = useState(steps.length);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      setShown((n) => n + 1);
      if (shown + 1 >= steps.length) setPlaying(false);
    }, 700);
    return () => clearTimeout(timer);
  }, [playing, shown, steps.length]);

  const used = steps.slice(0, shown).reduce((sum, s) => sum + s.tokens, 0);
  const toggle = () => {
    if (!playing && shown >= steps.length) setShown(1);
    setPlaying(!playing);
  };

  return (
    <div className="timeline">
      <div className="controls">
        <button type="button" onClick={toggle}>
          {playing ? "Pause" : t("Abspielen", "Replay")}
        </button>
        <label>
          <span className="visually-hidden">{t("Schritt", "Step")}</span>
          <input
            type="range"
            min={1}
            max={steps.length}
            value={shown}
            aria-valuetext={t(`Schritt ${shown} von ${steps.length}`, `Step ${shown} of ${steps.length}`)}
            onChange={(e) => {
              setPlaying(false);
              setShown(Number(e.target.value));
            }}
          />
        </label>
        <output>
          {t("Schritt", "Step")} {shown}/{steps.length}, {count(used, lang)} Tokens
        </output>
      </div>
      <ol>
        {steps.map((s, i) => {
          const failed = (s.data.failed as Failed[] | undefined) ?? [];
          const questions = (s.data.questions as string[] | undefined) ?? [];
          const subQuestion = s.data.sub_question as string | undefined;
          return (
            <li key={s.seq} data-shown={i < shown} data-current={i === shown - 1 || undefined}>
              <span className="agent" lang="en">{s.agent}</span>
              <div>
                <p lang="en">{s.summary}</p>
                {subQuestion && (
                  <p className="small" lang="de">
                    {subQuestion}
                  </p>
                )}
                {questions.length > 0 && (
                  <ul className="small" lang="de">
                    {questions.map((q) => (
                      <li key={q}>{q}</li>
                    ))}
                  </ul>
                )}
                {failed.length > 0 && (
                  <details>
                    <summary>{t("Zeigen, was durchfiel", "Show what failed")}</summary>
                    <ul className="removed">
                      {failed.map((f) => (
                        <li key={f.text}>
                          <q lang="de">{f.text}</q>
                          <span>{f.problems.map((p) => problemText(lang, p)).join(" ")}</span>
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
              <span className="tokens">{s.tokens > 0 ? count(s.tokens, lang) : ""}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
