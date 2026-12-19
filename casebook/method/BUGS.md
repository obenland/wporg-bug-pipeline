# Casebook extraction: fixed bugs

Follow `$CASEBOOK/EXTRACT.md` with these changes. These tickets are bugs that were closed as fixed, so most threads are short and the interesting part is how the fix differed from the report.

- Query: call `searchTickets` with `query: "type=defect (bug)&order=id"`, `resolution: "fixed"` (the separate parameter, so the filter applies), `limit: 50`, and the page numbers in your prompt. Check that every ticket returned has resolution fixed.
- Call `getTicket` with `{"id": N, "commentLimit": 8}` (not 500). The result also has `.metadata.changesets` with each commit's message; read those too.
- `outcome`: `accepted` when it was fixed as reported; `accepted-modified` when the fix took a different approach or scope than the reporter asked for; `superseded` when it was fixed by a broader change or redesign rather than for this report; `not-actionable` when "fixed" was used to close something that wasn't fixed.
- `shape`: what the fix did, one sentence, from the commits where there are any.
- `reasons`: only when someone explained a choice (why this fix, why not the proposed patch, why only part). Most records will have none.
- `principles`: tag only reasoning that was actually given; it is fine to leave the list empty.
- Add `"commits": [revision numbers]` to each record.

Write to `$CASEBOOK/raw/<BATCH>.jsonl` and `$CASEBOOK/ids/<BATCH>.txt` as EXTRACT.md says.
