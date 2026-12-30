import { pageMeta } from "@/lib/meta";
import { ExamplePage, findExample } from "@/views/ExamplePage";

type Props = { params: Promise<{ id: string }> };

// Made on the first visit, then cached: AWS Amplify rejects the long routing rules that ready-made pages create.
export const generateStaticParams = () => [];

export async function generateMetadata({ params }: Props) {
  const { id } = await params;
  return pageMeta("de", `/examples/${id}`, findExample(id).report.title);
}

export default async function Page({ params }: Props) {
  return <ExamplePage lang="de" id={(await params).id} />;
}
