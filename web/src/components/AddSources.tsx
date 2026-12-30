"use client";
import { ClipboardType, Globe } from "lucide-react";
import { Tabs } from "radix-ui";
import { type FormEvent, useState } from "react";
import { isWebAddress, parseLinks, PER_LIST, PER_REPORT } from "@/lib/desk/links";
import { errorText } from "@/lib/desk/messages";
import { type Lang, words } from "@/lib/lang";
import { Modal } from "./ui";

type Props = { lang: Lang; existing: string[]; code?: string; onAdd: (sources: { url: string; text?: string }[]) => void; onClose: () => void };

export function AddSources({ lang, existing, code, onAdd, onClose }: Props) {
  const t = words(lang);
  const [links, setLinks] = useState("");
  const [url, setUrl] = useState("");
  const [text, setText] = useState("");
  const [problem, setProblem] = useState<{ field: string; code: string } | undefined>(code ? { field: "links", code } : undefined);

  const fail = (field: string, code: string) => {
    setProblem({ field, code });
    document.getElementById(field)?.focus();
  };
  const addLinks = (e: FormEvent) => {
    e.preventDefault();
    const r = parseLinks(links, existing);
    if ("code" in r) return fail("links", r.code);
    onAdd(r.links.map((url) => ({ url })));
  };
  const addText = (e: FormEvent) => {
    e.preventDefault();
    const r = parseLinks(url, existing);
    if ("code" in r) return fail("text-url", r.code === "no_link" ? "bad_url" : r.code);
    if (r.links.length > 1 || !isWebAddress(r.links[0]!)) return fail("text-url", "bad_url");
    if (text.trim().length < 200) return fail("text", "paste_short");
    if (text.length > 60_000) return fail("text", "paste_long");
    onAdd([{ url: r.links[0]!, text }]);
  };
  const about = (field: string) => (problem?.field === field ? { "aria-invalid": true, "aria-describedby": `${field}-problem` } : {});
  const message = (field: string) =>
    problem?.field === field && (
      <p className="failure" id={`${field}-problem`} role="alert">
        {errorText(lang, problem.code)}
      </p>
    );

  return (
    <Modal open onOpenChange={(open) => !open && onClose()} title={t("Quellen hinzufügen", "Add sources")} close={t("Schließen", "Close")}>
      <p className="hint">
        {t(
          `Ein Bericht stützt sich auf höchstens ${PER_REPORT} Quellen, zum Beispiel Pressemitteilungen von Behörden, Verbänden oder Kammern.`,
          `A report rests on up to ${PER_REPORT} sources, for example press releases from authorities, associations or chambers.`,
        )}
      </p>
      <Tabs.Root defaultValue="links" onValueChange={() => setProblem(undefined)}>
        <Tabs.List className="choices" aria-label={t("Art der Quelle", "Kind of source")}>
          <Tabs.Trigger value="links">
            <Globe aria-hidden />
            {t("Webseite", "Website")}
          </Tabs.Trigger>
          <Tabs.Trigger value="text">
            <ClipboardType aria-hidden />
            {t("Kopierter Text", "Copied text")}
          </Tabs.Trigger>
        </Tabs.List>
        <Tabs.Content value="links" tabIndex={-1}>
          <form onSubmit={addLinks} noValidate>
            <label htmlFor="links">{t("Links zu öffentlichen Seiten", "Links to public pages")}</label>
            <textarea id="links" rows={3} autoFocus inputMode="url" autoCapitalize="off" spellCheck={false} placeholder="https://" value={links} onChange={(e) => (setLinks(e.target.value), setProblem(undefined))} {...about("links")} />
            {message("links")}
            <ul className="hint">
              <li>{t("Mehrere Links mit Leerzeichen oder in eigenen Zeilen eingeben.", "Separate several links with spaces or line breaks.")}</li>
              <li>{t("Gelesen wird nur sichtbarer Text. PDFs, Bilder und Seiten mit Anmeldung gehen nicht.", "Only visible text is read. PDFs, images and pages with a login do not work.")}</li>
              <li>{t("Geöffnet werden die Seiten erst, wenn Sie den Bericht schreiben lassen.", "The pages are opened when you have the report written.")}</li>
            </ul>
            <Foot lang={lang} used={existing.length} />
          </form>
        </Tabs.Content>
        <Tabs.Content value="text" tabIndex={-1}>
          <form onSubmit={addText} noValidate>
            <label htmlFor="text-url">{t("Adresse der Seite, von der der Text stammt", "Address of the page the text comes from")}</label>
            <input id="text-url" type="url" inputMode="url" placeholder="https://" value={url} onChange={(e) => (setUrl(e.target.value), setProblem(undefined))} {...about("text-url")} />
            {message("text-url")}
            <label htmlFor="text">Text</label>
            <textarea id="text" rows={6} value={text} onChange={(e) => (setText(e.target.value), setProblem(undefined))} {...about("text")} />
            {message("text")}
            <p className="hint">{t("Eingefügter Text wird im Bericht als nicht online geprüft gekennzeichnet.", "Pasted text is marked in the report as not checked online.")}</p>
            <Foot lang={lang} used={existing.length} />
          </form>
        </Tabs.Content>
      </Tabs.Root>
    </Modal>
  );
}

function Foot({ lang, used }: { lang: Lang; used: number }) {
  const t = words(lang);
  return (
    <div className="modal-foot">
      <label className="limit">
        {t("Quellen in der Liste", "Sources in the list")}
        <progress value={used} max={PER_LIST} />
        <span>
          {used} / {PER_LIST}
        </span>
      </label>
      <button type="submit" className="pill primary">
        {t("Hinzufügen", "Add")}
      </button>
    </div>
  );
}
