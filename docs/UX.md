# The app on one page

**Who comes:** someone in B2B marketing, sales or a small agency who needs a short German text about a
market question and will be asked "where does that number come from?". No account, no key, about two minutes.

**Idea:** a research notebook with three panels. Sources on the left, the report in the middle, the check of
every sentence on the right. A number in the text opens the source at the quoted words.

**Steps**

1. Add links or copied text, or take a prepared question that brings its sources.
2. Ask in the box at the bottom. Sources and quotes appear as they are really read and found.
3. Read. Hover a number to see the quote, click it to see the passage in the source.
4. Go through the checks and take out what you do not want.
5. Release. Only then can the report be copied, printed or downloaded.

## Layout, desktop from 1200 px

Measured on published pictures of the kind of tool this follows, then rounded to whole steps.

| Part | Size |
|---|---|
| Top bar | 60 px. Round mark 34, title 18 px, pill buttons 34 high with 8 between |
| Ground and panels | Tinted ground, white panels, radius 16, gap 12, no shadow |
| Panels | Sources 344, report flexible, checks 376. A source being read widens the left one to 32% (344 to 520) |
| Folded panel | Strip of 52 px with the icon of each source, or the count of each kind of check |
| Panel head | 48 px, 15 px medium, hairline below |
| Source row | 54 px. Icon 18 (menu on hover), title 13.5 and state 12, checkbox 18 right |
| Report | Column up to 720. Title 28/1.22, headings 16 semibold, text 15/1.75, citation circle 19 |
| Question | Bubble on the right, 18 radius, one tight corner |
| Box for the question | Up to 760 wide, radius 18, text 15, round button 40, suggestions as 32 px pills inside |
| Tiles for taking the report away | 2 x 2, 68 high, radius 12, one tint |
| Dialog | 640 wide, radius 20, two choices on top, the limit as a bar at the bottom |

Inter, one violet-grey scale and one violet accent. Green, amber and red only for check results, always with
their own icon and word. Hover is one step darker, selected is the violet tint, focus a 2 px violet ring.

## Smaller screens

- **900 to 1199 px:** the side panel opened last stays open, the other one is a strip.
- **Below 900 px:** three tabs under the bar: Sources, Report, Checks. Panels fill the screen, dialogs come up
  from the bottom, controls are at least 44 px high, inputs 16 px. A number in the text switches to the source,
  "To the report" goes back to the same number.

## Words on the first screen

German, English behind Settings. "Marktbericht mit Belegen", "Erste Quelle hinzufügen", "Oder einen fertigen
Bericht ansehen" with four saved reports marked "Beispiel", the box "Frage zum deutschen Markt" with four
prepared questions, and under it the reports left today and what happens to the data.

## States

| State | What the visitor sees |
|---|---|
| Empty | Both side panels say what will be there. The middle offers the first source and saved reports |
| Question without a source | The dialog for sources opens and says so. The question stays |
| Running | Steps with counts, the state of each source in its row, quotes as a list on the right, Stop in place of Send. A site that asks for a pause gets it, with the seconds shown |
| Page not readable | Which page and why. Paste its text, use another link or go on without it |
| Stopped or reloaded | "Angehalten", with Continue. Nothing is lost |
| Step failed | What failed, and Try again for this step only |
| Draft | Text with numbers, sentences by result: supported, partly, assessment, not supported |
| Sentence taken out | Struck through in the text and in the list, with Put back |
| No result | Why there is no report, the quotes that were found, change question or sources |
| Released | The date and name, open tiles, Edit again |
| Next question | A new report. The earlier one stays under Reports, in this browser only |
| Example | The same notebook, marked "Beispiel". Saved are the quotes, not the whole pages, and the source panel says so |
| Limit reached or live off | One line under the box; saved reports still open |

**What "supported" means here:** the quote and all numbers were found. It says nothing about meaning, and the
panel says that above the release button. "Partly" is used for one case that code can see: a year that stands
elsewhere on the page and not in the quote.

**Not on the tool page:** models, tokens, agents, test results. They are under "So funktioniert es". The saved
examples name the model that wrote them, because that is part of what they are.
