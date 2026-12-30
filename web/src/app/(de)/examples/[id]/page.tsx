import { pageMeta } from "@/lib/meta";
import { ExamplePage, exampleIds, findExample } from "@/views/ExamplePage";

type Props = { params: Promise<{ id: string }> };

export const dynamicParams = false;
export const generateStaticParams = exampleIds;

export async function generateMetadata({ params }: Props) {
  const { id } = await params;
  return pageMeta("de", `/examples/${id}`, findExample(id).report.title);
}

export default async function Page({ params }: Props) {
  return <ExamplePage lang="de" id={(await params).id} />;
}
