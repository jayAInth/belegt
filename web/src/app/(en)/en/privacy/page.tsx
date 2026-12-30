import { pageMeta } from "@/lib/meta";
import { Privacy } from "@/views/Privacy";

export const metadata = pageMeta("en", "/privacy", "Privacy");

export default function Page() {
  return <Privacy lang="en" />;
}
