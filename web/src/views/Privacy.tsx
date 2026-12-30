import { DocPage } from "@/components/DocPage";
import { type Lang, words } from "@/lib/lang";

export function Privacy({ lang }: { lang: Lang }) {
  const t = words(lang);
  return (
    <DocPage lang={lang} title={t("Datenschutz", "Privacy")}>
      <h1>{t("Datenschutz", "Privacy")}</h1>
      <h2>{t("Was gesendet wird", "What is sent")}</h2>
      <p>
        {t(
          "Ihre Frage, die Links und eingefügte Texte gehen an unseren Server. Der Server öffnet die Links und schickt die Frage und Ausschnitte der Seiten an einen KI-Dienst: Groq (USA) oder, wenn dessen Gratis-Kontingent voll ist, OpenRouter (USA), das den Text an den Betreiber des Modells weitergibt. Der Dienst erzeugt daraus den Bericht. Ihre IP-Adresse geben wir weder an ihn noch an die gelesenen Seiten weiter.",
          "Your question, the links and pasted texts go to our server. The server opens the links and sends the question and parts of the pages to an AI service: Groq (USA) or, when its free plan is full, OpenRouter (USA), which passes the text on to the company that runs the model. The service produces the report from them. We pass your IP address neither to it nor to the pages that are read.",
        )}
      </p>
      <p>{t("Geben Sie keine persönlichen oder vertraulichen Daten ein.", "Do not enter personal or confidential data.")}</p>
      <h2>{t("Was gespeichert wird", "What is stored")}</h2>
      <p>
        {t(
          "Auf unserem Server speichern wir weder Fragen noch Texte noch Berichte. Damit jeder nur eine begrenzte Zahl von Berichten am Tag erstellt, zählen wir Anfragen mit einem Code, der aus Ihrer IP-Adresse berechnet wird und sich jeden Tag ändert. Die IP-Adresse selbst speichert die App nicht. Die Zähler werden nach Ablauf gelöscht, meist innerhalb weniger Tage.",
          "On our server we store no questions, texts or reports. To limit the number of reports per person and day we count requests with a code that is calculated from your IP address and changes every day. The app does not store the IP address itself. The counters are deleted after they expire, usually within a few days.",
        )}
      </p>
      <p>
        {t(
          "Der Hoster der Website kann technische Zugriffsdaten wie die IP-Adresse verarbeiten.",
          "The website host may process technical access data such as the IP address.",
        )}
      </p>
      <h2>{t("Was in Ihrem Browser liegt", "What is kept in your browser")}</h2>
      <p>
        {t(
          "Damit beim Neuladen nichts verloren geht, liegen Ihre Eingaben, die gelesenen Texte, Ihre letzten Berichte und die gewählte Darstellung im Speicher Ihres Browsers. „Alle eigenen Berichte löschen“ im Menü „Einstellungen“ entfernt Eingaben, Texte und Berichte. Cookies setzt die App nicht.",
          "So that a reload loses nothing, your entries, the texts that were read, your latest reports and the chosen appearance are kept in the storage of your browser. “Delete all my reports” in the “Settings” menu removes entries, texts and reports. The app sets no cookies.",
        )}
      </p>
      <h2>{t("Kontakt", "Contact")}</h2>
      <p>Jayanth Balaji Uppu, <a href="mailto:j.uppu@yahoo.com">j.uppu@yahoo.com</a></p>
    </DocPage>
  );
}
