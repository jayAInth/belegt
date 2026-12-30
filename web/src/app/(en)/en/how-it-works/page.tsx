import { pageMeta } from "@/lib/meta";
import { HowItWorks } from "@/views/HowItWorks";

export const metadata = pageMeta("en", "/how-it-works", "How it works");

export default function Page() {
  return <HowItWorks lang="en" />;
}
