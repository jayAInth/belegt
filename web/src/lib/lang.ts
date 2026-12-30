export type Lang = "de" | "en";

/** Both languages stand next to each other in the code: `t("Weiter", "Continue")`. */
export const words = (lang: Lang) => (de: string, en: string) => (lang === "de" ? de : en);

/** German pages live at the root, English ones under /en. */
export const path = (lang: Lang, to: string) => (lang === "de" ? to : to === "/" ? "/en" : `/en${to}`);
