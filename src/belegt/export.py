"""Markdown and self-contained HTML versions of a finished report."""

import html
import re
from urllib.parse import quote as url_quote

from .models import Citation, Report

DEMO_NOTE = (
    "DEMO: Seiten und Branche sind erfunden, die Modellantworten sind aufgezeichnet. "
    "Kein Ergebnis über einen echten Markt."
)
METHOD = (
    "Jeder Tatsachensatz trägt mindestens ein Zitat, das wörtlich auf der verlinkten Seite "
    "gefunden wurde. Sätze mit dem Zusatz „Einschätzung“ sind Folgerungen des Modells."
)


def quote_link(url: str, quote: str) -> str:
    """Link that makes browsers scroll to the quote on the source page (text fragment)."""
    if "#" in url:
        return url
    words = quote.split()
    if len(words) > 10:
        start, end = " ".join(words[:5]), " ".join(words[-5:])
        fragment = f"{url_quote(start, safe='')},{url_quote(end, safe='')}"
    else:
        fragment = url_quote(quote, safe="")
    return f"{url}#:~:text={fragment.replace('-', '%2D')}"


def _numbered(report: Report) -> dict[tuple[str, str], int]:
    numbers: dict[tuple[str, str], int] = {}
    for sentence in report.sentences():
        for c in sentence.citations:
            numbers.setdefault((c.source, c.quote), len(numbers) + 1)
    return numbers


def _facts(report: Report) -> list[str]:
    lines = [
        f"Frage: {report.question}",
        f"Modell: {report.model}",
        f"Erstellt: {report.created_at}",
    ]
    if report.approval:
        lines.append(f"Freigegeben von: {report.approval.reviewer}")
    return lines


def _md(text: str) -> str:
    """Escape text from the model or a web page so that it cannot add markup or links."""
    return re.sub(r"([\\`*_{}\[\]<>#|!])", r"\\\1", " ".join(text.split()))


def to_markdown(report: Report) -> str:
    numbers = _numbered(report)
    urls = {s.id: s for s in report.sources}
    out = [f"# {_md(report.title)}", ""]
    if report.mode == "demo":
        out += [f"> **{DEMO_NOTE}**", ""]
    out += [f"- {_md(line)}" for line in _facts(report)] + ["", METHOD, ""]
    for section in report.sections:
        out += [f"## {_md(section.heading)}", ""]
        parts = []
        for s in section.sentences:
            marks = "".join(
                f"[^{n}]" for n in sorted({numbers[(c.source, c.quote)] for c in s.citations})
            )
            label = "*Einschätzung:* " if s.kind == "assessment" else ""
            parts.append(f"{label}{_md(s.text)}{marks}")
        out += [" ".join(parts), ""]
    for (source, quote), number in numbers.items():
        src = urls[source]
        link = quote_link(src.url, quote).replace(")", "%29").replace("(", "%28")
        out.append(
            f"[^{number}]: „{_md(quote)}“ - [{_md(src.publisher)}: {_md(src.title)}]({link}), "
            f"abgerufen am {src.fetched_at[:10]}"
        )
    return "\n".join(out) + "\n"


_STYLE = """
:root{color-scheme:light dark}
body{max-width:44rem;margin:2rem auto;padding:0 1rem;font:1.05rem/1.65 Georgia,serif}
h1{line-height:1.2}h2{margin-top:2rem;font-size:1.25rem}
.meta,.note,footer{font:.875rem/1.5 system-ui,sans-serif}
.demo{border:2px solid;padding:.6rem .8rem;font-weight:700}
.assessment{font-style:italic}
sup a{text-decoration:none;padding:0 .15em}
li{margin:.6rem 0}q{font-style:normal}
"""


def to_html(report: Report) -> str:
    e = html.escape
    numbers = _numbered(report)
    sources = {s.id: s for s in report.sources}

    def mark(c: Citation) -> str:
        n = numbers[(c.source, c.quote)]
        return f'<sup><a href="#beleg-{n}" title="{e(c.quote)}">{n}</a></sup>'

    body = [f"<h1>{e(report.title)}</h1>"]
    if report.mode == "demo":
        body.append(f'<p class="demo">{e(DEMO_NOTE)}</p>')
    body.append('<ul class="meta">' + "".join(f"<li>{e(x)}</li>" for x in _facts(report)) + "</ul>")
    body.append(f'<p class="note">{e(METHOD)}</p>')
    for section in report.sections:
        body.append(f"<h2>{e(section.heading)}</h2><p>")
        for s in section.sentences:
            text = e(s.text)
            if s.kind == "assessment":
                text = f'<span class="assessment">Einschätzung: {text}</span>'
            body.append(text + "".join(mark(c) for c in s.citations))
        body.append("</p>")
    body.append("<footer><h2>Belege</h2><ol>")
    for (source, quote), n in numbers.items():
        src = sources[source]
        body.append(
            f'<li id="beleg-{n}"><q>{e(quote)}</q><br>'
            f'<a href="{e(quote_link(src.url, quote))}" rel="noreferrer">{e(src.publisher)}: '
            f"{e(src.title)}</a>, abgerufen am {e(src.fetched_at[:10])}</li>"
        )
    body.append("</ol></footer>")
    return (
        '<!doctype html>\n<html lang="de"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">"
        f"<title>{e(report.title)}</title><style>{_STYLE}</style></head><body>\n"
        + "\n".join(body)
        + "\n</body></html>\n"
    )
