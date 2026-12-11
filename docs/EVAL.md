# Accuracy evaluation

- Date: 2026-12-11  ·  Model: **keyword rules fallback (no API key)**  ·  Test set: `data/labeled_test.csv` (20 hand-labeled tickets, not used in the prompt or samples)
- Time: 0.0s  ·  Retries triggered: 0  ·  Fell back to rules: 0

> ⚠️ This is the keyword fallback, and its keyword list was written while looking at this test set, so this number is optimistic (overfit). Use it only as a sanity check; the Claude run is the real result.

| Field | Accuracy |
|---|---|
| Category | 95% (19/20) |
| Priority | 75% (15/20) |
| Sentiment | 50% (10/20) |
| Team | 95% (19/20) |
| Priority within ±1 level | 100% |
| **All 4 fields correct** | **35%** (7/20) |

## Mismatches (expected → predicted)

| ID | Ticket | Differences |
|---|---|---|
| T01 | I cancelled my gym membership plan in the app on the 2nd, but you char… | sentiment: Negative → Frustrated |
| T03 | The app says my food was delivered but no one came to my door. I'm sti… | priority: P2 → P3; sentiment: Frustrated → Negative |
| T05 | I'm not receiving the password reset email. Checked spam too. How else… | sentiment: Neutral → Negative |
| T06 | The app freezes on the splash screen since this morning's update. Andr… | priority: P2 → P3 |
| T08 | It would be great to have a split-bill option when ordering with frien… | sentiment: Neutral → Positive |
| T10 | Can I tip my delivery partner after the order is completed?… | category: Other → Order & Delivery; priority: P4 → P3; sentiment: Neutral → Negative; team: Customer Success → Logistics |
| T11 | My wallet balance of Rs 5,000 disappeared overnight and I got an OTP I… | sentiment: Frustrated → Negative |
| T12 | Received shoes in size 8 instead of 10. Need an exchange, no rush.… | sentiment: Neutral → Negative |
| T14 | I got a new phone number. How do I update it on my profile?… | sentiment: Neutral → Negative |
| T15 | The price at checkout was Rs 50 higher than what the menu showed. Plea… | priority: P3 → P2 |
| T18 | Payments are failing for everyone in my office since 10am. Your status… | sentiment: Frustrated → Negative |
| T19 | Are your stores open on public holidays?… | priority: P4 → P3 |
| T20 | Please close my account and delete my data. I no longer use the servic… | sentiment: Neutral → Negative |
