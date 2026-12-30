import { pageMeta } from "@/lib/meta";
import { Privacy } from "@/views/Privacy";

export const metadata = pageMeta("de", "/privacy", "Datenschutz");

export default function Page() {
  return <Privacy lang="de" />;
}
