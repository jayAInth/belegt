import { pageMeta } from "@/lib/meta";
import { HowItWorks } from "@/views/HowItWorks";

export const metadata = pageMeta("de", "/how-it-works", "So funktioniert es");

export default function Page() {
  return <HowItWorks lang="de" />;
}
