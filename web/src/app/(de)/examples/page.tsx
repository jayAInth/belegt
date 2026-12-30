import { pageMeta } from "@/lib/meta";
import { Examples } from "@/views/Examples";

export const metadata = pageMeta("de", "/examples", "Berichte");

export default function Page() {
  return <Examples lang="de" />;
}
