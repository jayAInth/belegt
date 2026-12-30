import Link from "next/link";

export default function NotFound() {
  return (
    <section className="intro">
      <h1>This page does not exist</h1>
      <p>
        <Link href="/">Go to the saved reports</Link>
      </p>
    </section>
  );
}
