import "@fontsource-variable/inter/index.css";
import type { ReactNode } from "react";
import { type Lang, words } from "@/lib/lang";
import { THEME_SCRIPT } from "@/lib/site";
import { Tips } from "./Tips";
import "@/app/globals.css";

/** The document around every page of both languages. */
export function Frame({ lang, children }: { lang: Lang; children: ReactNode }) {
  const t = words(lang);
  return (
    <html lang={lang} suppressHydrationWarning>
      {/* eslint-disable-next-line @next/next/no-head-element -- a root layout of the App Router renders its own head */}
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <a className="skip" href="#main">
          {t("Zum Inhalt", "Skip to content")}
        </a>
        <Tips>{children}</Tips>
      </body>
    </html>
  );
}
