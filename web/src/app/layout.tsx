import "@fontsource-variable/instrument-sans/index.css";
import "@fontsource-variable/source-serif-4/index.css";
import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Belegt: market reports with checked quotes", template: "%s | Belegt" },
  description:
    "German B2B market reports in which every factual sentence carries a quote that was found on the page it links to.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <header className="site">
          <Link href="/" className="brand" lang="de">
            Belegt
          </Link>
          <nav aria-label="Main">
            <Link href="/#reports">Reports</Link>
            <Link href="/comparison/">Comparison</Link>
            <a href="https://github.com/jayAInth/belegt">Code</a>
          </nav>
        </header>
        <main id="main">{children}</main>
        <footer className="site small">
          Everything here is a saved run with its date. This site calls no model and has no server.
          The reports are test material, not advice.
        </footer>
      </body>
    </html>
  );
}
