Model: gemini-3.5-flash-lite. Intents run: 30.

| Metric | Result |
|---|---|
| Task success | 29/30 (97%) |
| Constraint violations | 0 |
| Avg tool calls per intent | 4.8 |
| Avg latency per intent | 15.4 s |
| Avg tokens per intent (input / output) | 5328 / 69 |
| Avg cost per intent at list price | $0.00177 |

Food not in the dataset for that city, so success means saying so: 5, 15, 20, 29

Failed intents:
- 2 "get me a light jain lunch": "I couldn't find any Jain restaurants or dishes available right now. Would you like to try a light vegetarian option inst"
