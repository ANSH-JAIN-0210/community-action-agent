# Common Ground

Each of eight areas has two actions. The policy uses online logistic regression per action with a bias, a log-scaled measurement and normalized hashed words and adjacent word pairs. Existing two-coefficient models expand on their next update. A random choice on 20% of first attempts keeps both options in circulation. Each decision stores the policy version, predicted success and action probability.

An owner can report one outcome after processing. An unresolved first attempt schedules the other action once, without email. Both attempts update the model. The displayed Brier score averages squared prediction errors on first attempts with feedback. It excludes legacy predictions and forced retries. Feedback is self-reported and may be biased. Anonymous browser keys provide case isolation but anyone can generate new keys. Use a trusted cohort for evaluation.

## Running the service

Use Python 3.12 on Linux, PostgreSQL 16 and the packages in requirements.txt. Set DATABASE_URL and run python server.py. This applies the additive schema upgrade under a database lock before starting Gunicorn. Keep the existing database and back it up before an upgrade.

WEB_CONCURRENCY defaults to 2 and DB_POOL_SIZE to 6 connections per process. JOB_THREADS defaults to 1 per process. To scale execution separately, set JOB_THREADS to 0 on the web tier and run replicas of python worker.py against the initialized database. Budget database connections across both tiers. Workers hold a row lock during tool execution. Keep outbound timeouts bounded. Inspect cases with failures >= 5 before resetting failures and due for retry.

Email requires RESEND_API_KEY, MAIL_FROM and OUTREACH_RECIPIENTS (comma separated). The stop URL currently targets the Render domain. Use a continuously running worker for scheduled delivery.

## Verification

Run python -m unittest -v with TEST_DATABASE_URL pointing to a disposable PostgreSQL database. The integration test creates and removes an isolated schema. The simulation uses invented rewards and a fixed random seed. Measure actual results on a representative cohort before claiming better outcomes.

## Accounts and tools

Register over HTTPS for a 12-hour session. The database stores password hashes and session token digests. Signing out revokes that session. Guest browser keys retain access to old guest cases. Only signed-in outcomes update the shared policy. Self-registration does not verify organizational membership. Quotas use the server-observed address and account identifier. Configure trusted proxy handling for your ingress before increasing traffic.

Research queries use Crossref and may use OpenAlex. Private memory searches up to 100 successful cases in the same area for the same owner using token overlap and a small synonym dictionary. The optional OpenAI Responses planner needs OPENAI_API_KEY, with PLANNER_MODEL as an optional override. When enabled, signed-in users opt in per case. Its output is advisory text. Approved email recipients receive the result including any generated plan. Local plans remain available during provider outages.

## SMS evaluation

The derived sms.json weights use the SMS Spam Collection by Tiago Almeida and José Hidalgo, UCI Machine Learning Repository, https://doi.org/10.24432/C5CC84 (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). The classifier hashes words, aggregates document frequencies and compares their smoothed class frequencies. Run python sms.py PATH_TO_UCI_ZIP to regenerate. The evaluation removes exact duplicates after case and whitespace normalization. Similar templates may still appear on both sides. Smoothing was adjusted after an initial evaluation and the split was reshuffled. Treat these numbers as development results. Spam labels cannot establish whether an offer is fraudulent.

Run python benchmark.py PATH_TO_UCI_ZIP with TEST_DATABASE_URL on a disposable local PostgreSQL instance. This uses Flask test clients with distinct simulated addresses and a temporary schema, submits the messages then processes the queue. It excludes TLS, public hosting and third-party service latency.

## Local chat and identity

Chat downloads Qwen2.5 0.5B Instruct using WebLLM 0.2.79. WebGPU is required. The browser caches weights and sends no messages to the application until a user transfers a draft and submits a case. The current tab uses the last four messages with truncation. A two-choice bandit adapts short versus explanatory prompts separately for questions and tasks. Clearing chat resets its preferences. Model weights stay fixed.

For optional organization login, configure OIDC_ISSUER, OIDC_CLIENT_ID, OIDC_CLIENT_SECRET, SESSION_SECRET and PUBLIC_ORIGIN. Register /sso/callback on the public origin. OIDC_DOMAIN restricts verified email domains. Set REQUIRE_SSO=1 only after testing the provider. Existing guest cases remain associated with their original key. The activity table records processing, failure, delivery and feedback events. It has no tamper-proof retention guarantee.

## Public input replay

Run python replay.py ../work/public --download with Python 3.12 and the project dependencies. It tests both strategies for each record. Public APIs change. The 2026-12-31 run used 1,021 records and 2,042 action calls. Research uses a simulated outage for bulk replay and a separate live Crossref lookup. These tests check handling of real inputs and basic output properties. They do not measure resolution rates.

| Area | Input source | Records and transformation |
|---|---|---|
| Scams | UCI SMS Spam Collection | 100 messages |
| Employment | NYC Open Data kpav-sd4t | 100 job titles and agencies |
| Education | Paulo Cortez, UCI Student Performance, https://doi.org/10.24432/C5TG7T | 395 first math grades converted from 20 points to percentages |
| Food | NYC Open Data if26-z6xq | 100 food scrap drop-off sites, composting only |
| Civic | NYC Open Data erm2-nwe9 | 100 closed 311 records with elapsed days |
| Energy | Luis Candanedo, UCI Appliances Energy Prediction, https://doi.org/10.24432/C5VC8G | 136 complete days summed to kWh |
| Accessibility | Microsoft VS Code public issue tracker | 40 accessibility issue titles with pull requests excluded |
| Research | Crossref Works | 50 climate adaptation paper titles |

Where no count was available, replay passed zero as a placeholder. Exact source requests appear in replay.py. UCI inputs are used under CC BY 4.0. Raw records stay outside the repository.
