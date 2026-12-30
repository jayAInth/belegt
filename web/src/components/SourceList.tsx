"use client";
import { ClipboardType, EllipsisVertical, ExternalLink, FileText, Globe, Layers, LoaderCircle, Plus, Trash2, TriangleAlert } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import { useEffect, useState } from "react";
import type { Item } from "@/lib/desk/items";
import { PER_REPORT } from "@/lib/desk/links";
import { reasonText } from "@/lib/desk/messages";
import type { Activity } from "@/lib/desk/run";
import { type Lang, words } from "@/lib/lang";
import type { Look } from "./Notebook";

const busyWith = (item: Item, activity?: Activity) => (activity && "slot" in activity && activity.slot === item.sheet?.slot ? activity : undefined);

export function SourceMark({ item, activity }: { item: Item; activity?: Activity }) {
  if (busyWith(item, activity)) return <LoaderCircle className="spin" aria-hidden />;
  if (item.sheet?.failed) return <TriangleAlert className="tone-failed" aria-hidden />;
  return item.pasted ? <ClipboardType className="tone-pasted" aria-hidden /> : <Globe className="tone-web" aria-hidden />;
}

type Props = {
  lang: Lang;
  items: Item[];
  activity?: Activity;
  ticked: number;
  busy: boolean;
  onAdd: () => void;
  onTick: (item: Item) => void;
  onRemove: (url: string) => void;
  look: Look;
};

export function SourceList({ lang, items, activity, ticked, busy, onAdd, onTick, onRemove, look }: Props) {
  const t = words(lang);
  return (
    <div className="panel-body sources">
      <button type="button" className="pill block" onClick={onAdd} disabled={busy}>
        <Plus aria-hidden />
        {t("Quelle hinzufügen", "Add source")}
      </button>
      {items.length === 0 ? (
        <div className="nothing">
          <Layers aria-hidden />
          <p>
            <strong>{t("Noch keine Quellen", "No sources yet")}</strong>
          </p>
          <p>{t("Fügen Sie Links zu öffentlichen Seiten oder kopierten Text hinzu. Der Bericht verwendet nur, was hier steht.", "Add links to public pages or copied text. The report uses only what is listed here.")}</p>
        </div>
      ) : (
        <>
          <p className="picked">
            {t(`${ticked} von höchstens ${PER_REPORT} ausgewählt`, `${ticked} of up to ${PER_REPORT} selected`)}
          </p>
          <ul className="rows">
            {items.map((item) => {
              const { sheet } = item;
              const readable = Boolean(sheet?.found);
              return (
                <li key={item.url} data-failed={sheet?.failed ? true : undefined} data-busy={busyWith(item, activity) ? true : undefined}>
                  <span className="lead-icon">
                    <SourceMark item={item} activity={activity} />
                    <ItemMenu lang={lang} item={item} onOpen={readable ? () => look.read(sheet!.slot) : undefined} onRemove={item.listed && !busy && !sheet ? () => onRemove(item.url) : undefined} />
                  </span>
                  <Row slot={sheet?.slot} readable={readable} onOpen={() => look.read(sheet!.slot)}>
                    <span className="name" lang={sheet?.page ? "de" : undefined}>
                      {item.title}
                    </span>
                    <span className="meta">
                      <State lang={lang} item={item} activity={busyWith(item, activity)} />
                    </span>
                  </Row>
                  <input
                    type="checkbox"
                    checked={item.on}
                    disabled={busy || (!item.on && ticked >= PER_REPORT)}
                    onChange={() => onTick(item)}
                    aria-label={t(`Für den nächsten Bericht verwenden: ${item.title}`, `Use for the next report: ${item.title}`)}
                  />
                </li>
              );
            })}
          </ul>
        </>
      )}
    </div>
  );
}

function Row({ slot, readable, onOpen, children }: { slot?: string; readable: boolean; onOpen: () => void; children: React.ReactNode }) {
  return readable ? (
    <button type="button" className="row" data-slot={slot} onClick={onOpen}>
      {children}
    </button>
  ) : (
    <div className="row">{children}</div>
  );
}

function ItemMenu({ lang, item, onOpen, onRemove }: { lang: Lang; item: Item; onOpen?: () => void; onRemove?: () => void }) {
  const t = words(lang);
  return (
    <DropdownMenu.Root modal={false}>
      <DropdownMenu.Trigger className="icon-button more" aria-label={t(`Mehr zu ${item.title}`, `More about ${item.title}`)}>
        <EllipsisVertical aria-hidden />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content className="menu" align="start" sideOffset={4} collisionPadding={8}>
          {onOpen && (
            <DropdownMenu.Item onSelect={onOpen}>
              <FileText aria-hidden />
              {t("Text ansehen", "View text")}
            </DropdownMenu.Item>
          )}
          <DropdownMenu.Item asChild>
            <a href={item.sheet?.page?.url ?? item.url} target="_blank" rel="noreferrer">
              <ExternalLink aria-hidden />
              {t("Originalseite öffnen", "Open original page")}
            </a>
          </DropdownMenu.Item>
          {onRemove && (
            <DropdownMenu.Item onSelect={onRemove}>
              <Trash2 aria-hidden />
              {t("Aus der Liste entfernen", "Remove from the list")}
            </DropdownMenu.Item>
          )}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

function State({ lang, item, activity }: { lang: Lang; item: Item; activity?: Activity }) {
  const t = words(lang);
  const { sheet, site } = item;
  if (sheet?.failed) return `${t("Nicht gelesen", "Not read")}: ${reasonText(lang, sheet.failed)}`;
  if (activity?.kind === "read") return t("Wird geöffnet", "Opening");
  if (sheet?.pause) return <Pause lang={lang} until={sheet.pause.until} />;
  if (activity?.kind === "extract") return t("Zitate werden gesucht", "Looking for quotes");
  if (sheet?.found) {
    const n = sheet.found.items.length;
    return `${site} · ${n === 0 ? t("nichts zur Frage gefunden", "nothing about the question") : n === 1 ? t("1 Zitat", "1 quote") : t(`${n} Zitate`, `${n} quotes`)}${item.pasted ? t(" · eingefügt", " · pasted") : ""}`;
  }
  if (sheet?.page) return `${site} · ${t("gelesen", "read")}`;
  if (sheet) return `${site} · ${t("wartet", "waiting")}`;
  return item.pasted ? `${site} · ${t("eingefügter Text", "pasted text")}` : site;
}

/** Some sites ask for time between two requests. */
export function Pause({ lang, until }: { lang: Lang; until: number }) {
  const t = words(lang);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const s = Math.max(0, Math.ceil((until - now) / 1000));
  return t(`Seite verlangt Pause, noch ${s} s`, `Site asks for a pause, ${s} s left`);
}
