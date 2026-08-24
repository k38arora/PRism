# EXPORT-77 — Cap the size of synchronous CSV exports

## Description
Reports are timing out and taking the primary database down with them. Someone
exported the entire orders table on Tuesday afternoon and we had a 40 second
stall across the whole app.

We need an upper bound on how much a synchronous export is allowed to pull.
Dana has been looking at the query timings and has the number.

## Comments
- pm-jordan: 5000 rows feels about right to me, that's already a big spreadsheet for anyone to open.
- dba-dana: I ran the numbers properly. 5000 is too conservative — we're fine up to 10000 rows, p99 is 1.8s there. Anything over 10000 should return a 413 and point people at the async export endpoint.
- pm-jordan: Fair enough, let's go with Dana's number.
