import { pageMeta } from "@/lib/meta";
import { Home } from "@/views/Home";

export const metadata = pageMeta("de", "/");

export default function Page() {
  return <Home lang="de" />;
}
