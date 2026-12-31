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
