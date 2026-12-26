# [Twiggy Genie](https://twiggy-genie-six-sigma.vercel.app)

Food ordering by chat. A commerce backend, a remote MCP server and a web app where
the Genie agent finds food, fills the cart and orders only after you say yes.

**Live:** [Twiggy Genie](https://twiggy-genie-six-sigma.vercel.app)
**MCP endpoint:** https://twiggy-genie-six-sigma.vercel.app/mcp (Streamable HTTP)

## Get a test token

```bash
curl -X POST https://twiggy-genie-six-sigma.vercel.app/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Every call creates a fresh user and returns `{"token": "..."}`.

- diet: `veg`, `jain`, `eggetarian`, `nonveg`
- allergens: `peanut`, `tree_nut`, `dairy`, `gluten`, `soy`, `egg`, `shellfish`
- city: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune

## Connect an MCP client

Send the token as `Authorization: Bearer <token>`.

```bash
# MCP Inspector (command line)
npx @modelcontextprotocol/inspector --cli https://twiggy-genie-six-sigma.vercel.app/mcp \
  --header "Authorization: Bearer <token>" --method tools/list

# Claude Code
claude mcp add --transport http twiggy https://twiggy-genie-six-sigma.vercel.app/mcp \
  --header "Authorization: Bearer <token>"
```

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`,
`place_order`, `track_order`, `cancel_order`. All have typed input and output schemas.
`place_order` needs the `confirmation_id` from `preview_order`. The id is tied to one user,
one cart and one address, works once and expires in 10 minutes.

## Run locally

Python 3.13 and a Postgres database.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows. Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # fill in the values
python -m scripts.seed          # loads 120 restaurants and 3000 dishes
uvicorn main:app --reload
```

`.env`: `DATABASE_URL`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` (any OpenAI compatible API).

## Tests

```bash
python -m pytest -q
```

18 tests of the safety rules on an in-memory database. No LLM or network needed.

## Evals

```bash
python -m evals.run_evals --limit 30     # app must be running on localhost:8000
```

The script runs the sample intents end to end and checks the real cart and order,
not the model's words. Details are in `evals/report.md` and `evals/results.json`.

Latest run on the live app, gemini-3.5-flash-lite, 30 intents:

| Metric | Result |
|---|---|
| Task success | 30/30 (100%) |
| Constraint violations | 0 |
| Avg tool calls per intent | 4.5 |
| Avg latency per intent | 19.9 s |
| Avg tokens per intent (input / output) | 5137 / 57 |
| Avg cost per intent at list price | $0.00168 |

For 4 intents (5, 15, 20, 29) the dataset has no matching food in that city, so success
means saying so and ordering nothing.

The first run passed 24/30. Four failures were the eval expecting food that does not exist
in that city. In two (9 and 16) the agent asked "should I add it?" instead of adding the
dish and showing the preview, so its instructions were changed. The second run passed 29/30: one intent
(2, "light jain lunch") said nothing was available; code now drops diet and meal words
from the search text. The run above includes that fix. LLM answers vary, so another run can differ a little.

## Choices and limits

- The dataset has no user location, so a user sits at the centre of their city.
- ETA = prep time + 3 minutes per km in a straight line.
- A restaurant is closed when `is_open` is false. `open_hours` is shown but not enforced.
- Order status is simulated from elapsed time: accepted at 30 s, preparing at 2 min,
  out for delivery at 4 min, delivered at 6 min. It can be cancelled until preparing.
- The budget limits search results and warns in the preview. It does not block an order.
- Above Rs 2000 `place_order` also needs `confirm_large_order=true`. In the web app the
  user has to say yes twice. An outside MCP client sends that flag itself.
- Allergy, price and "yes" words typed in chat are read with simple English patterns.
- The MCP library's DNS rebinding check is off: it protects local servers, and this one
  is public and needs a bearer token.
- With several dishes in the cart, "make it two" may change a different dish than meant. The
  preview shows the quantities before anything is ordered.
- The free LLM tier has rate limits, so a reply can be slow or ask you to try again.

## Test login

Web app: [Twiggy Genie](https://twiggy-genie-six-sigma.vercel.app) (demo account, test data only)

- Email: `twiggy.demo@example.com`
- Password: `TwiggyDemo@2026`
- Profile: vegetarian, peanut allergy, budget Rs 500, Bengaluru

## Feature status

| Feature | Status |
|---|---|
| M1 Auth and profile | Done |
| M2 Commerce API and order simulator | Done |
| M3 MCP server, 8 tools | Done |
| M4 Genie agent | Done |
| M5 Guardrails in code | Done |
| M6 Evals | Done, 30 intents |
| G1 Streaming and tool trace | Done |
| G2 Preference memory | Not done |
| G3 Live tracking over SSE or WebSocket | Done, Server-Sent Events |
| Bonus: Voice ordering (speech in and out) | Done |
| Other bonus features | Not done |

## AI usage log

I built this with an AI assistant (Claude).

| Date | AI did | I did |
|---|---|---|
| 25 Dec | Planned the structure, wrote the backend, MCP server, agent and web app code | Ran the code, set up GitHub, Neon, Vercel and the Gemini key, tested each step and reported errors |
| 25-26 Dec | Helped fix errors, wrote evals, tests and docs | Ran evals and tests, deployed and checked the live app |
| 26 Dec | Wrote the voice ordering code | Tested it with a real microphone, reported the cut-off sentence bug, checked the fix |
| 26 Dec | Wrote live order tracking (SSE) | Tested all status changes and cancel, then deployed |

## Voice ordering

Press **Speak**, talk, then pause. Genie reads the reply aloud. Spoken text goes through the same chat route and guardrails as typed text. It uses the browser's speech features, so it needs a supporting browser such as Chrome.
