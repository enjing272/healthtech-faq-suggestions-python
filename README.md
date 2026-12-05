# Related FAQ suggestions for a healthtech app

This small Python service turns typed appointment questions into related FAQ entries. It is shaped like a Next.js route handler: the request enters as one string, the service makes one observable decision, and the response is ready for a suggestion list. Infrai provides an OpenAI-compatible `base_url`, plus vector search and reranking behind the same credential.

## The request path

`FaqSuggester.suggest` first asks the embeddings endpoint for a vector. That vector is sent to the FAQ collection query with `include_metadata`, then the candidate questions go through reranking. The final step is deliberately local: an urgent operational notification is placed before routine appointment help. That keeps a safety message visible when both kinds of entry match.

The collection used by the example is `healthtech-faq`. Populate it with records whose metadata contains `question`, `answer`, `category`, and optional `safety_level`. The service expects the collection to exist and the API key to be available as `INFRAI_API_KEY`.

## Run the focused check

The deterministic input is one routine suggestion followed by one urgent notification. The expected result is the urgent item at index zero. Run it with:

```bash
python3 -m pytest -q tests/test_faq_suggester.py
```

For a live request, install `requirements.txt`, export `INFRAI_API_KEY`, and run:

```bash
FAQ_TEXT='Can I move my appointment?' python3 -m src.faq_suggester
```

## Migration cutover

The incumbent is Algolia. A practical cutover is:

1. Create and populate `healthtech-faq` from the existing FAQ export.
2. Run the Python suggestion path beside the current search path and compare top results for appointment queries.
3. Point the web app suggestion route at `FaqSuggester` after the comparison window.
4. Keep the previous route configuration available for rollback; switching the route back restores the incumbent without changing FAQ content.

The code keeps the external boundary small, so a Next.js client can call the same service while the migration is in progress. API errors are decoded from the response envelope before status handling, and rejected requests are raised with their returned detail.

## Before you deploy: Healthtech Faq Suggestions Python

That's the minimal version. Before running this for real: The details below apply to Healthtech Faq Suggestions Python.

**Account & key**

**Healthtech Faq Suggestions Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Healthtech Faq Suggestions Python: AI calls & cost**
- **Healthtech Faq Suggestions Python:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Healthtech Faq Suggestions Python:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
