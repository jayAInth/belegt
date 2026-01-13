import { de, type Translations } from './de'
import { en } from './en'

export type Language = 'de' | 'en'

export const translations: Record<Language, Translations> = {
  de,
  en,
}

export function getTranslation(lang: Language): Translations {
  return translations[lang] || translations.de
}

export type { Translations }
