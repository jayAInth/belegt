"use client";
import { BookOpenText, Check, ChevronRight, CircleHelp, Code, ExternalLink, Languages, LibraryBig, Monitor, Moon, Plus, Quote, Settings, ShieldCheck, Sun, Trash2 } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { DropdownMenu } from "radix-ui";
import { useState, useSyncExternalStore } from "react";
import { desk, useDesk } from "@/lib/desk/store";
import { type Lang, path, words } from "@/lib/lang";
import { AUTHOR, CODE, OTHERS, THEME_KEY } from "@/lib/site";
import { Confirm } from "./ui";

/** `notebook`: the title in the bar names what is open, so it is the main heading. */
export function TopBar({ lang, title, notebook }: { lang: Lang; title: string; notebook?: boolean }) {
  const Title = notebook ? "h1" : "p";
  const t = words(lang);
  const router = useRouter();
  const here = usePathname().replace(/^\/en(?=\/|$)/, "") || "/";
  const current = (to: string) => (here === to ? ("page" as const) : undefined);
  return (
    <header className="topbar">
      <Link href={path(lang, "/")} className="mark" aria-label={t("Belegt, zum aktuellen Bericht", "Belegt, to the current report")}>
        <Quote aria-hidden />
      </Link>
      <Title className="notebook-title" lang={here === "/" || here.startsWith("/examples/") ? "de" : undefined}>
        {title}
      </Title>
      <nav aria-label={t("Hauptmenü", "Main menu")}>
        <button
          type="button"
          className="pill strong"
          onClick={() => {
            desk.fresh();
            router.push(path(lang, "/"));
          }}
        >
          <Plus aria-hidden />
          <span>{t("Neuer Bericht", "New report")}</span>
        </button>
        <Link href={path(lang, "/examples")} className="pill" aria-current={current("/examples")}>
          <LibraryBig aria-hidden />
          <span>{t("Berichte", "Reports")}</span>
        </Link>
        <Link href={path(lang, "/how-it-works")} className="pill wide-only" aria-current={current("/how-it-works")}>
          <CircleHelp aria-hidden />
          <span>{t("So funktioniert es", "How it works")}</span>
        </Link>
      </nav>
      <Menu lang={lang} here={here} />
    </header>
  );
}

type Theme = "system" | "light" | "dark";
const themeListeners = new Set<() => void>();
const readTheme = (): Theme => (document.documentElement.dataset.theme as Theme | undefined) ?? "system";
const watchTheme = (l: () => void) => (themeListeners.add(l), () => void themeListeners.delete(l));
function setTheme(theme: string) {
  if (theme === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  try {
    if (theme === "system") localStorage.removeItem(THEME_KEY);
    else localStorage.setItem(THEME_KEY, theme);
  } catch {
    /* Then the choice lasts until the page is closed. */
  }
  themeListeners.forEach((l) => l());
}

function Menu({ lang, here }: { lang: Lang; here: string }) {
  const t = words(lang);
  const theme = useSyncExternalStore(watchTheme, readTheme, () => "system" as Theme);
  const { job, past } = useDesk();
  const [asking, setAsking] = useState(false);
  const other = lang === "de" ? "en" : "de";
  const label = t("Einstellungen und mehr", "Settings and more");
  const themes = [
    ["system", t("Wie das Gerät", "Same as device"), Monitor],
    ["light", t("Hell", "Light"), Sun],
    ["dark", t("Dunkel", "Dark"), Moon],
  ] as const;
  return (
    <>
      <DropdownMenu.Root modal={false}>
        <DropdownMenu.Trigger className="pill" aria-label={label}>
          <Settings aria-hidden />
          <span className="wide-only">{t("Einstellungen", "Settings")}</span>
        </DropdownMenu.Trigger>
        <DropdownMenu.Portal>
          <DropdownMenu.Content className="menu" align="end" sideOffset={6} collisionPadding={8}>
            <DropdownMenu.Label>{t("Darstellung", "Appearance")}</DropdownMenu.Label>
            <DropdownMenu.RadioGroup value={theme} onValueChange={setTheme}>
              {themes.map(([value, name, Icon]) => (
                <DropdownMenu.RadioItem key={value} value={value} onSelect={(e) => e.preventDefault()}>
                  <Icon aria-hidden />
                  {name}
                  <DropdownMenu.ItemIndicator>
                    <Check aria-hidden />
                  </DropdownMenu.ItemIndicator>
                </DropdownMenu.RadioItem>
              ))}
            </DropdownMenu.RadioGroup>
            <DropdownMenu.Separator />
            {/* A plain link: the other language is a separate document with its own lang attribute. */}
            <DropdownMenu.Item asChild>
              <a href={path(other, here)} lang={other} hrefLang={other}>
                <Languages aria-hidden />
                {other === "en" ? "English" : "Deutsch"}
              </a>
            </DropdownMenu.Item>
            <DropdownMenu.Item asChild>
              <Link href={path(lang, "/how-it-works")}>
                <CircleHelp aria-hidden />
                {t("So funktioniert es", "How it works")}
              </Link>
            </DropdownMenu.Item>
            <DropdownMenu.Item asChild>
              <Link href={path(lang, "/privacy")}>
                <ShieldCheck aria-hidden />
                {t("Datenschutz", "Privacy")}
              </Link>
            </DropdownMenu.Item>
            <DropdownMenu.Item disabled={!job && !past.length} onSelect={() => setAsking(true)}>
              <Trash2 aria-hidden />
              {t("Alle eigenen Berichte löschen", "Delete all my reports")}
            </DropdownMenu.Item>
            <DropdownMenu.Separator />
            <DropdownMenu.Item asChild>
              <a href={CODE} target="_blank" rel="noreferrer">
                <Code aria-hidden />
                {t("Quellcode", "Source code")}
                <ExternalLink className="end" aria-hidden />
              </a>
            </DropdownMenu.Item>
            <DropdownMenu.Sub>
              <DropdownMenu.SubTrigger>
                <BookOpenText aria-hidden />
                {t("Weitere Projekte", "Other projects")}
                <ChevronRight className="end" aria-hidden />
              </DropdownMenu.SubTrigger>
              <DropdownMenu.Portal>
                <DropdownMenu.SubContent className="menu" sideOffset={4} collisionPadding={8}>
                  {Object.entries(OTHERS).map(([name, url]) => (
                    <DropdownMenu.Item asChild key={name}>
                      <a href={url}>{name}</a>
                    </DropdownMenu.Item>
                  ))}
                </DropdownMenu.SubContent>
              </DropdownMenu.Portal>
            </DropdownMenu.Sub>
            <DropdownMenu.Label className="author" lang="en">
              {AUTHOR}
            </DropdownMenu.Label>
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>
      <Confirm
        open={asking}
        onOpenChange={setAsking}
        title={t("Alle eigenen Berichte löschen?", "Delete all your reports?")}
        text={t("Berichte, Quellen und Eingaben verschwinden aus diesem Browser. Das lässt sich nicht rückgängig machen.", "Reports, sources and entries disappear from this browser. This cannot be undone.")}
        yes={t("Alle löschen", "Delete all")}
        no={t("Abbrechen", "Cancel")}
        onYes={desk.wipe}
      />
    </>
  );
}
