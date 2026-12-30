import { pageMeta } from "@/lib/meta";
import { Examples } from "@/views/Examples";

export const metadata = pageMeta("en", "/examples", "Reports");

export default function Page() {
  return <Examples lang="en" />;
}
