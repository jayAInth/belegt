import type { ReactNode } from "react";
import { Frame } from "@/components/Frame";
import { siteMeta } from "@/lib/meta";

/** AWS Amplify answers in-app navigation to ready-made pages with a full page, so the browser reloads and loses unsaved work. */
export const dynamic = "force-dynamic";

export const metadata = siteMeta("en");

export default function Layout({ children }: { children: ReactNode }) {
  return <Frame lang="en">{children}</Frame>;
}
