# Engineering decisions

Decisions 1 to 4 are about the web app. 5 to 12 were made for the Python version; the app follows 5, 6, 9,
10 and 11 as well.

## 1. The app takes the simple path, not the graph

The evaluation found one agent at least as accurate as four roles, for about a third of the tokens (see
decision 7). So the app has no planner and no reviewer model: quotes per page, one draft, checks in code,
one correction. The graph stays in Python as documented research.

It is not exactly the measured single call. Quotes are fetched per page first, for two reasons: each
request must end well before the host's 60 seconds, and a writer that only gets confirmed quotes cannot
bring its own. The evaluation showed what that split costs, namely lost context. Therefore the writer also
sees the text around each quote, which the Python writer does not.

*Rejected:* a second model that reviews sentences. It is one more call over the whole text, and in the
measurement the graph that had it was not better supported. A person has to compare anyway, so the interface
makes that quick: sources, report and checks stand side by side, and a number in the text opens the passage.
The checks panel groups sentences only by what code can know. A year found elsewhere on the page counts as
"partly", because the quote alone does not show it.

## 2. Many short requests, with the state in the browser and signatures on it

A host that stops requests after 60 seconds and keeps no memory leaves two places for the state: a database
or the browser. The browser is simpler and stores nothing about visitors. It cannot be trusted, so every
step hands out sealed tokens: the question, the hash and the years of each page, the confirmed quotes with
their context, and the draft. A step opens only tokens of its own run. A seal does not stop someone from
sending the same token a thousand times, so the server also counts the steps of each run in the table that
holds the daily limit.

The same state makes stop, reload and "try this step again" one mechanism: the next open step is worked
out from what is there (`web/src/lib/desk/run.ts`).

After a run the browser keeps the page texts, so that a citation can open the source at the quoted words. The
last twelve reports stay as well. When the browser's storage is full, the page texts of earlier reports are
dropped first.

*Rejected:* background jobs and a stream for the whole run. The first needs storage, the second dies at 60
seconds.

## 3. A public page reader is an attack surface

The reader in `web/src/lib/web` does what `netguard.py` and `fetch.py` do: resolve once, refuse if any
address is not public, connect to exactly that address, check the peer again, and repeat all of it for every
redirect and for robots.txt. Plus: ports 80 and 443, no credentials, cookies or proxy settings, limits for
unpacked bytes, time and redirects. Nesting is capped, because the HTML parser became extremely slow on
hundreds of thousands of open tags; a test found that.

PDFs are left out. A PDF parser is a large piece of code to run on files that strangers choose, and the
visitor can paste the text.

Several German authorities ask for 10 to 30 seconds between requests. The server does not hold a request
open for that. It returns a signed ticket, the browser counts down and works on the other pages meanwhile.

*Rejected:* a ready-made article extractor. They drop tables, and tables are where the numbers are. Quotes
are checked against the same text the model saw, so some leftover menu text does no harm.

## 4. German reports only, and no web search

The number check reads German notation. In an English report "1,234" and "1.234" would mean the opposite, and
a reader could not compare an English sentence with a German quote at a glance. The interface can be
English, the report cannot.

Search needs another paid key and brings pages nobody chose. Prepared questions with known pages help
visitors who have no link. The Python version can search.

## 5. The writer cites evidence IDs, not quotes

Researchers return quotes. Code looks each one up in the stored page text and drops it if it is
not there. What is left gets an ID, and the writer may only refer to IDs. So the writer has no way
to add a quote or a link, and a report can only contain quotes that were found.

*Rejected:* letting the writer quote directly and checking afterwards. That is what the single
agent in the evaluation does; its misses show up as "quote not found".

## 6. Code decides what code can decide

Two checks need no model: the quote must be on the page (only typography, case and whitespace may
differ), and every number in the sentence must be in its quotes. Years are the exception. They may
be anywhere on the cited page, because pages often state the reference year once, in the heading.
Rounded or calculated numbers fail on purpose.

A model then reviews what passed, for errors code cannot see: wrong group, wrong period, added
claims. It gets the text around each quote, because a table row means nothing without its header.

*Rejected:* a confidence score from the model. Nobody can act on "0.83".

*Learned:* the first version showed the reviewer one quote after another, and it rejected true
sentences that needed two quotes together. Now all quotes of a sentence are listed and numbered
first. The regression test is `test_reviewer_sees_all_quotes_of_a_sentence_together`.

## 7. Four model roles, and when one would be better

| Role | Why it is separate |
|---|---|
| Planner | Produces search queries before any page exists. |
| Researcher | Runs in parallel, reads long page text, has no say in the report. |
| Writer | Never sees page text, only short confirmed quotes. |
| Reviewer | Did not write the sentence it judges. |

The old version also had a coordinator, an analyst and an editor. The coordinator was control flow,
which belongs in code. The analyst wrote SWOT tables and recommendations and the editor checked
facts, both without opening a page.

**On the evaluation, one agent was the better choice.** With two or three known pages that fit in
one prompt, a single call had more fully supported facts for roughly a third of the tokens (see the
README). Each hand-over in the graph shortens what the next role knows: the writer sees quotes
without the page, and most of its misses are small losses of context, such as a period, a scope or a caveat.

The one topic where the graph covered clearly more had the longest and messiest sources, which hints
at where it could pay off, but one topic proves nothing.

So the roles are a bet on cases this evaluation barely contains: more text than fits in one prompt,
runs that must survive a crash, and searches with many weak pages. For known pages, the sensible
product is one call plus the code checks from decision 6. That is what the web app does.

## 8. LangGraph only, with SQLite

LangGraph gives three things that would otherwise be hand-written: parallel branches whose finished
results survive a failure, a checkpoint after each step, and a pause that can last days until a
person decides. CrewAI was named in the old README but never used; it is gone.

*Rejected:* Postgres, Redis, Celery, LanguageTool and Kubernetes from the old version. One user and
a handful of runs need one process and two SQLite files.

## 9. No result is a result

Without search results, readable pages, evidence or at least three verified facts, the run stops,
says why and writes no report. The old version answered a missing search tool with five invented
sources and "15% jährlich". Tests cover each of these stops.

Budgets (model calls, tokens, pages, time) work the same way. The run pauses at the last checkpoint
and `belegt resume` continues it with a higher limit. The check runs before each call, so one call
can go over the token limit, but no further call starts.

## 10. The address check happens at the connection

Checking a URL and then fetching it leaves a gap: the name can resolve to another address the second
time. Here the name is resolved once, every returned address is checked, and the connection goes to
that address. Redirects open new connections and pass the same check. This relies on replacing the
connection pool inside httpx, which has no public option for it; the tests would fail if an update
broke that.

*Rejected:* a block list of host names. It misses decimal IPs, IPv6 forms and DNS changes.

## 11. Page text is material, never an instruction

Page text appears only inside marked blocks in user messages, and it cannot close its block. More
important is what a successful injection could reach: the researcher has no tools, its answer must
fit a schema, links are never taken from page text, and quotes are looked up. The remaining risk is a
page that states something false. The quote is then real and the claim still wrong, which is why the
source stands next to every sentence and a person releases the report. One demo page contains a
planted instruction.

## 12. Short quotes in git, full pages only locally

Saved evaluations carry quotes of at most 400 characters and links. Page texts stay in the local
`.belegt` folder. The cost: others can recompute the scores from the saved files, but must fetch the
pages again to repeat the runs, and pages change.

## 13. Another model takes over when one is full

The public site runs on free plans, which allow few requests a day and a minute. The server therefore has an ordered list of models. When one is full, down, too slow or refuses a text, the next one gets the same request, and a full model is skipped until it says it has room again. If all are full for only a few seconds, the server waits. If they are full for hours, the visitor reads that today's free requests are used up, and the saved examples still work.

Rejected: a paid plan, because this is a demo without a budget; and a gateway service in between, because the rule is about 60 lines and needs no further account.
