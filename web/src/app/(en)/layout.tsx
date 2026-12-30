import type { ReactNode } from "react";
import { Frame } from "@/components/Frame";
import { siteMeta } from "@/lib/meta";

export const metadata = siteMeta("en");

export default function Layout({ children }: { children: ReactNode }) {
  return <Frame lang="en">{children}</Frame>;
}
