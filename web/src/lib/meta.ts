import type { Metadata } from "next";
import { type Lang, path, words } from "./lang";

/** `SITE_URL` makes the links in previews absolute. Set it when the site moves to another address. */
const base = new URL(process.env.SITE_URL?.trim() || "https://belegt.amplify.app");

export function siteMeta(lang: Lang): Metadata {
  const t = words(lang);
  const title = t("Belegt: Marktberichte, die man nachprüfen kann", "Belegt: market reports you can check");
  const description = t(
    "Frage und Links eingeben, Entwurf mit Zitaten prüfen, Bericht laden. Jede Tatsache zeigt die Stelle, auf der sie beruht.",
    "Enter a question and links, check the draft with its quotes, download the report. Every fact shows the passage it rests on.",
  );
  return {
    metadataBase: base,
    title: { default: title, template: "%s | Belegt" },
    description,
    openGraph: { title, description, siteName: "Belegt", type: "website", locale: lang === "de" ? "de_DE" : "en_GB", images: [{ url: "/preview.png", width: 1200, height: 630 }] },
    twitter: { card: "summary_large_image" },
  };
}

export const pageMeta = (lang: Lang, to: string, title?: string): Metadata => ({
  ...(title && { title }),
  alternates: { canonical: path(lang, to), languages: { de: to, en: path("en", to) } },
});
