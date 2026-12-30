import { pageMeta } from "@/lib/meta";
import { Home } from "@/views/Home";

export const metadata = pageMeta("en", "/");

export default function Page() {
  return <Home lang="en" />;
}
