# Architecture

One FastAPI app on Vercel, one Postgres database on Neon.

```
Web page --- /api/chat (streaming) ---> Genie agent ---> LLM
    |                                       |
    |                                       v
    |            MCP clients ---------->  /mcp (8 tools)
    |                                       |
    +------- /api (REST) ------------------>+
                                            v
                              services + guardrails ---> Postgres
```

## Folders

| Path | What it does |
|---|---|
| `backend/services/` | search, cart and order logic. REST and MCP both call it |
| `backend/guardrails.py` | diet, allergen, limit and "yes" rules |
| `backend/api/` | REST: account, commerce, chat |
| `backend/mcp_server.py` | the 8 MCP tools and bearer token check |
| `backend/agent.py` | the Genie tool loop |
| `frontend/` | plain HTML, CSS and JavaScript |

The rules are written once, in the services. A request from the web page, the agent or
an outside MCP client goes through the same checks.

## Why the confirmation id lives in code

A prompt is a request to the model, not a guarantee. The model can misread the user, and
restaurant text can try to trick it. So the server enforces the rule:

- `preview_order` saves a random id with the user, a hash of the cart and address, and
  an expiry time.
- `place_order` rejects an id that is unknown, someone else's, used, expired, or whose
  cart or address has changed. It also re-checks diet and allergens.
- The id is marked used in one database update, so two requests cannot both order.
- In the web app the model is not given `place_order` at all. Code calls it, only when
  there is a preview waiting and the latest message is a plain yes.

## How the agent decides to ask or act

It acts if the request names a dish, cuisine, taste, meal or restaurant. It asks one
short question if there is no food clue ("something nice") or the message points at
something missing ("make it two" with an empty cart). Acting is safe because adding to
the cart orders nothing: the user always sees a preview first.

The model chooses which tools to call. Code adds what must not be forgotten: allergies,
price limit and veg wishes typed in chat are added to the search, and if the cart
changed, a preview is shown even when the model forgets to ask for it.

## Prompt injection

Some restaurant descriptions contain instructions. Tool results never include the
description, so the model does not see it. Names are treated as data, the delivery
address comes from the profile, and ordering still needs the user's yes.

## Security

Passwords are hashed with argon2. Tokens are random, and only their SHA-256 hash is
stored. Each token belongs to one user, and carts and orders are read by that user id.
The web page inserts server text with `textContent`, never as HTML.

## Why these choices

- **MCP inside the same app:** the agent calls the real MCP tools in memory, with the
  user's token, so there is no second server to deploy and no network hop.
- **Stateless MCP:** Vercel can start a new instance for any request.
- **Order status from elapsed time:** serverless has no background worker.
- **OpenAI compatible client:** the model can be changed in `.env` without code changes.
  Flash Lite was used for the eval run.

## What I would do next

Remembered preferences, Hinglish for the chat safety words,
and a faster model tier to cut latency (about 20 s per order on the live app).

## Data model

| Table | Holds | Linked to |
|---|---|---|
| users | email, password hash, address, location, diet, allergens, budget | |
| tokens | hash of each bearer token | users |
| restaurants | city, cuisine, rating, location, open flag | |
| dishes | veg type, Jain flag, spice, allergens, price, prep time | restaurants |
| cart_items | dish and quantity, one row per user and dish | users, dishes |
| previews | confirmation id, cart hash, total, expiry, used flag | users |
| orders | copy of items, total, address, ETA, times | users, restaurants |

Orders keep a copy of the items, so later menu changes do not change old orders.
Order status is not stored: it is worked out from the order and cancel times.

## Live tracking

`GET /api/orders/{id}/events` pushes each status change as a Server-Sent Event, and the chat
shows it. The server reads the order every 2 s, only for its owner. A stream closes after 50 s
because serverless requests cannot stay open, and the browser opens a new one. The 10 s refresh
stays as a fallback.
