# Design decisions

Each entry gives **the choice, the alternatives, why, and the trade-off.**

## D1. Fixed label sets as `Literal` types, defined once
- **Alternatives:** free-text labels; enums duplicated in the prompt, the DB and the JS.
- **Why:** filters and charts need a fixed set of values. A single definition feeds the prompt, the validation, the API filters (`?priority=P9` → 422) and the frontend dropdowns (`/api/meta`).
- **Trade-off:** adding a category means a code change, which is acceptable for a set that rarely changes.

## D2. One prompt returning all fields at once
- **Alternatives:** separate calls for category, priority and reply.
- **Why:** 1 call instead of 3 to 5, so it's cheaper and faster, and the reply stays consistent with the category.
- **Trade-off:** a single bad field means re-asking for everything (handled by the retry).

## D3. Retry that sends back the validation error, not a blind retry
- **Why:** at `temperature=0`, a blind retry would just repeat the same mistake. Showing the model the exact Pydantic error ("priority: Input should be 'P1','P2','P3' or 'P4'") lets it fix that specific field. Capped at 3 attempts to limit cost.
- **Tested** with a fake LLM that returns garbage, wrong values, missing keys and extra keys.

## D4. Keyword fallback instead of an error
- **Why:** the app stays usable if the API is down, the key is missing (for examiners running it locally), or the output is still broken after retries. `source` tells the agent a result came from the fallback, so nothing is hidden.
- **Trade-off:** the fallback is much less accurate, especially for sentiment.

## D5. `temperature=0`
- **Why:** classification should be repeatable. The same ticket getting the same label makes the accuracy number meaningful.

## D6. Store results in SQLite
- **Why:** the dashboard and filters read from the DB, so the AI isn't called again for every view. The brief requires SQLite. Indexed columns keep the filters fast.

## D7. Parallel AI calls for batches (5 at a time)
- **Why:** 40 tickets one after another take ~80s; 5 at a time take ~15s. Five is low enough to stay under API rate limits.
- **Detail:** only the AI calls run in parallel. Database writes stay on the request thread, because SQLite sessions aren't thread-safe.
- **Trade-off:** still a synchronous request. A background job queue would be the next step at scale.

## D8. Forgiving CSV parsing with hard limits
- **Why:** real exports differ (`Body` vs `body`, Excel's hidden start-of-file marker). Bad rows are skipped and counted instead of failing the whole upload. Limits (200 KB, 50 rows, 2,000 characters per ticket) cap cost and protect against abuse.

## D9. Results sorted by priority, then newest
- **Why:** an agent opening the table should see P1s first, which is the whole point of triage.

## D10. Dashboard follows the active filters
- **Why:** `/api/stats` uses the same `Filters` dependency as `/api/tickets`, so the charts always match the table (e.g. filter Team = Payments to see that team's workload).

## D11. Chart.js bundled locally, not loaded from a CDN
- **Why:** lets the Content-Security-Policy allow only `'self'` scripts, removes a third-party dependency at runtime, and works offline.

## D12. Separate labeled test set
- **Why:** measuring accuracy on the sample tickets would test on examples the system was designed around. The 20 test tickets are separate and never appear in the prompt.
