# Accuracy evaluation

- Date: 2026-12-11  ·  Model: **Gemini (gemini-3.5-flash-lite)**  ·  Test set: `data/labeled_test.csv` (20 hand-labeled tickets, not used in the prompt or samples)
- Time: 124.6s  ·  Retries triggered: 0  ·  Fell back to rules: 1

| Field | Accuracy |
|---|---|
| Category | 90% (18/20) |
| Priority | 85% (17/20) |
| Sentiment | 60% (12/20) |
| Team | 90% (18/20) |
| Priority within ±1 level | 100% |
| **All 4 fields correct** | **50%** (10/20) |

## Mismatches (expected → predicted)

| ID | Ticket | Differences |
|---|---|---|
| T02 | I was promised a refund for my damaged headphones two weeks ago. Still… | sentiment: Negative → Frustrated |
| T03 | The app says my food was delivered but no one came to my door. I'm sti… | priority: P2 → P3; sentiment: Frustrated → Negative |
| T04 | I see three purchases from your store in another city that I did not m… | sentiment: Negative → Frustrated |
| T06 | The app freezes on the splash screen since this morning's update. Andr… | priority: P2 → P3; sentiment: Negative → Neutral |
| T08 | It would be great to have a split-bill option when ordering with frien… | sentiment: Neutral → Positive |
| T10 | Can I tip my delivery partner after the order is completed?… | category: Other → Order & Delivery; team: Customer Success → Logistics |
| T13 | Downloading my monthly statement gives an 'unknown error' message. Tri… | sentiment: Negative → Neutral |
| T15 | The price at checkout was Rs 50 higher than what the menu showed. Plea… | sentiment: Negative → Neutral |
| T16 | The sandwich bread was stale and hard. Pretty disappointed.… | category: Order & Delivery → Feedback; priority: P3 → P4; team: Logistics → Customer Success |
| T17 | I returned 2 items but got a refund only for one. Please refund the ot… | sentiment: Negative → Neutral |
