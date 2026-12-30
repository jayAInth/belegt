import Link from "next/link";
import type { ReactNode } from "react";
import { type Lang, path, words } from "@/lib/lang";
import { AUTHOR, CODE, OTHERS } from "@/lib/site";
import { TopBar } from "./TopBar";

/** The pages beside the notebook: one panel under the same bar. */
export function DocPage({ lang, title, children }: { lang: Lang; title: string; children: ReactNode }) {
  const t = words(lang);
  return (
    <div className="app">
      <TopBar lang={lang} title={title} />
      <main className="panel doc" id="main" tabIndex={-1}>
        <div className="panel-body" tabIndex={0} role="region" aria-label={title}>
          <div className="doc-column">
            {children}
            <footer className="imprint">
              <p>
                <span lang="en">{AUTHOR}</span> · <a href={CODE}>{t("Quellcode", "Source code")}</a> · <Link href={path(lang, "/how-it-works")}>{t("So funktioniert es", "How it works")}</Link> · <Link href={path(lang, "/privacy")}>{t("Datenschutz", "Privacy")}</Link>
              </p>
              <p>
                {t("Weitere Projekte:", "Other projects:")}{" "}
                {Object.entries(OTHERS).map(([name, url], i) => (
                  <span key={name}>
                    {i > 0 && ", "}
                    <a href={url}>{name}</a>
                  </span>
                ))}
              </p>
            </footer>
          </div>
        </div>
      </main>
    </div>
  );
}
