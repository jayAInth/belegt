# Engineering decisions

## 1. The writer cites evidence IDs, not quotes

Researchers return quotes. Code looks each one up in the stored page text and drops it if it is
not there. What is left gets an ID, and the writer may only refer to IDs. So the writer has no way
to add a quote or a link, and a report can only contain quotes that were found.

*Rejected:* letting the writer quote directly and checking afterwards. That is what the single
agent in the evaluation does; its misses show up as "quote not found".

## 2. Code decides what code can decide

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

## 3. Four model roles, and when one would be better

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
product is one call plus the code checks from decision 2.

## 4. LangGraph only, with SQLite

LangGraph gives three things that would otherwise be hand-written: parallel branches whose finished
results survive a failure, a checkpoint after each step, and a pause that can last days until a
person decides. CrewAI was named in the old README but never used; it is gone.

*Rejected:* Postgres, Redis, Celery, LanguageTool and Kubernetes from the old version. One user and
a handful of runs need one process and two SQLite files.

## 5. No result is a result

Without search results, readable pages, evidence or at least three verified facts, the run stops,
says why and writes no report. The old version answered a missing search tool with five invented
sources and "15% jährlich". Tests cover each of these stops.

Budgets (model calls, tokens, pages, time) work the same way. The run pauses at the last checkpoint
and `belegt resume` continues it with a higher limit. The check runs before each call, so one call
can go over the token limit, but no further call starts.

## 6. The address check happens at the connection

Checking a URL and then fetching it leaves a gap: the name can resolve to another address the second
time. Here the name is resolved once, every returned address is checked, and the connection goes to
that address. Redirects open new connections and pass the same check. This relies on replacing the
connection pool inside httpx, which has no public option for it; the tests would fail if an update
broke that.

*Rejected:* a block list of host names. It misses decimal IPs, IPv6 forms and DNS changes.

## 7. Page text is material, never an instruction

Page text appears only inside marked blocks in user messages, and it cannot close its block. More
important is what a successful injection could reach: the researcher has no tools, its answer must
fit a schema, links are never taken from page text, and quotes are looked up. The remaining risk is a
page that states something false. The quote is then real and the claim still wrong, which is why the
source stands next to every sentence and a person releases the report. One demo page contains a
planted instruction.

## 8. Short quotes in git, full pages only locally

Saved evaluations carry quotes of at most 400 characters and links. Page texts stay in the local
`.belegt` folder. The cost: others can recompute the scores from the saved files, but must fetch the
pages again to repeat the runs, and pages change.
