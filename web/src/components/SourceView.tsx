"use client";
import { ArrowLeft, ChevronDown, ExternalLink, Minimize2, TextQuote } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { type Item, quotesOf } from "@/lib/desk/items";
import { count, date, quoteLink } from "@/lib/format";
import { type Lang, words } from "@/lib/lang";
import { markQuotes } from "@/lib/report/locate";
import type { Look, Tab } from "./Notebook";
import { IconButton } from "./ui";

/** The text of one source with its quotes marked. Saved examples hold the quotes only. */
export function SourceView({ lang, item, look, onClose, back }: { lang: Lang; item: Item; look: Look; onClose: () => void; back?: Tab }) {
  const t = words(lang);
  const { page, text, slot } = item.sheet!;
  const { quote } = look.view;
  const quotes = quotesOf(item.sheet);
  const [guide, setGuide] = useState(true);
  const body = useRef<HTMLDivElement>(null);
  const lines = useMemo(() => (text ? markQuotes(text, item.sheet!.found!.items.map((q) => q.quote)) : undefined), [text, item.sheet]);

  useEffect(() => {
    const target = body.current?.querySelector<HTMLElement>("mark[data-on]");
    if (!target) return;
    target.focus({ preventScroll: true });
    const box = body.current!;
    const offset = target.getBoundingClientRect().top - box.getBoundingClientRect().top;
    box.scrollTo({ top: box.scrollTop + offset - box.clientHeight * 0.35 });
  }, [quote, look.view.at]);

  return (
    <>
      <header className="panel-head">
        <h2 id="sources-title">{t("Quelle", "Source")}</h2>
        <button type="button" className="back" onClick={onClose}>
          <ArrowLeft aria-hidden />
          {back === "report" ? t("Zum Bericht", "To the report") : back === "checks" ? t("Zur Prüfung", "To the checks") : t("Alle Quellen", "All sources")}
        </button>
        <IconButton className="collapse" label={t("Zurück zur Liste", "Back to the list")} onClick={onClose}>
          <Minimize2 />
        </IconButton>
      </header>
      <div className="panel-body source-view" ref={body} tabIndex={0} role="region" aria-label={item.title}>
        <h3 className="source-title" lang="de">
          {item.title}
        </h3>
        <p className="meta">
          {item.site} · {item.pasted ? <strong>{t("von Ihnen eingefügt, nicht online geprüft", "pasted by you, not checked online")}</strong> : page && t(`gelesen am ${date(page.fetched_at, lang)}`, `read on ${date(page.fetched_at, lang)}`)}
          {text && ` · ${count(text.length, lang)} ${t("Zeichen", "characters")}`}
        </p>
        <a className="inline-link" href={!quote || item.pasted ? (page?.url ?? item.url) : quoteLink(page?.url ?? item.url, quote)} target="_blank" rel="noreferrer">
          <ExternalLink aria-hidden />
          {quote && !item.pasted ? t("Stelle auf der Originalseite öffnen", "Open this passage on the original page") : t("Originalseite öffnen", "Open original page")}
        </a>
        {lines ? (
          <>
            <section className="guide">
              <h4>
                <button type="button" aria-expanded={guide} onClick={() => setGuide(!guide)}>
                  <TextQuote aria-hidden />
                  {quotes.length === 1 ? t("1 Zitat zur Frage", "1 quote about the question") : t(`${quotes.length} Zitate zur Frage`, `${quotes.length} quotes about the question`)}
                  <ChevronDown className="end" aria-hidden />
                </button>
              </h4>
              {guide && (
                <ul lang="de">
                  {quotes.map((q) => (
                    <li key={q}>
                      <button type="button" aria-current={q === quote || undefined} onClick={() => look.read(slot, q)}>
                        {q}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <div className="page-text" lang="de">
              {lines.map((pieces, i) =>
                pieces.length ? (
                  <p key={i}>
                    {pieces.map((p, n) => {
                      if (!p.quotes.length) return <span key={n}>{p.text}</span>;
                      const active = quote !== undefined && p.quotes.includes(quote);
                      return (
                        <mark key={n} data-on={active || undefined} tabIndex={active ? -1 : undefined}>
                          {p.text}
                        </mark>
                      );
                    })}
                  </p>
                ) : null,
              )}
            </div>
          </>
        ) : (
          <>
            <p className="hint">{t("Hier liegen nur die zitierten Stellen. Den ganzen Text lesen Sie auf der Originalseite.", "Only the quoted passages are kept here. Read the full text on the original page.")}</p>
            <ul className="passages" lang="de">
              {quotes.map((q) => (
                <li key={q}>
                  <mark data-on={q === quote || undefined} tabIndex={q === quote ? -1 : undefined}>
                    {q}
                  </mark>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </>
  );
}
