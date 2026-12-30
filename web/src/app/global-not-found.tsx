import type { Metadata } from "next";
import Link from "next/link";
import { DocPage } from "@/components/DocPage";
import { Frame } from "@/components/Frame";

export const metadata: Metadata = { title: "Seite nicht gefunden | Belegt" };

export default function NotFound() {
  return (
    <Frame lang="de">
      <DocPage lang="de" title="Seite nicht gefunden">
        <h1>Diese Seite gibt es nicht</h1>
        <p>
          <Link href="/">Zum aktuellen Bericht</Link>
        </p>
        <p lang="en">
          This page does not exist. <Link href="/en">Go to the current report</Link>
        </p>
      </DocPage>
    </Frame>
  );
}
