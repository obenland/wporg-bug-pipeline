# Casebook extraction: bugs closed without a fix

Follow `$CASEBOOK/EXTRACT.md` with these changes. These are Meta Trac bugs closed as invalid, worksforme, duplicate, reported-upstream or maybelater. What matters is why it wasn't treated as a bug to fix here: intended behavior, can't reproduce, belongs elsewhere, or later.

- Query: call `searchTickets` with `query: "type=defect (bug)&order=id"`, the `resolution` your prompt names as the separate parameter, `limit: 50`, and the page numbers in your prompt.
- Call `getTicket` with `{"id": N, "commentLimit": 8}`.
- `outcome`:
  - `declined`: the team said it is intended behavior, by design, or not worth changing; and `maybelater`.
  - `not-actionable`: can't reproduce, user error, support question, spam, or no detail.
  - `superseded`: a duplicate (put `"duplicate_of": N` in the record when the thread names it), or reported upstream (say where in `notes`: core Trac, GlotPress, bbPress, a GitHub repo…).
  - `accepted` or `accepted-modified` only if something was in fact changed despite the resolution.
- `reasons`: the explanation given, verbatim, at most 25 words. "Intended behavior" explanations matter most.
- Add `"commits": [revision numbers]` when there are any.

Write to `$CASEBOOK/raw/<BATCH>.jsonl` and `$CASEBOOK/ids/<BATCH>.txt` as EXTRACT.md says.
