# Common Ground

Each of eight areas has two actions. The policy uses online logistic regression per action with a bias, a log-scaled measurement and normalized hashed words and adjacent word pairs. Existing two-coefficient models expand on their next update. A random choice on 20% of first attempts keeps both options in circulation. Each decision stores the policy version, predicted success and action probability.

An owner can report one outcome after processing. An unresolved first attempt schedules the other action once, without email. Both attempts update the model. The displayed Brier score averages squared prediction errors on first attempts with feedback. It excludes legacy predictions and forced retries. Feedback is self-reported and may be biased. Anonymous browser keys provide case isolation but anyone can generate new keys. Use a trusted cohort for evaluation.

## Running the service

Use Python 3.12 on Linux, PostgreSQL 16 and the packages in requirements.txt. Set DATABASE_URL and run python server.py. This applies the additive schema upgrade under a database lock before starting Gunicorn. Keep the existing database and back it up before an upgrade.

WEB_CONCURRENCY defaults to 2 and DB_POOL_SIZE to 6 connections per process. JOB_THREADS defaults to 1 per process. To scale execution separately, set JOB_THREADS to 0 on the web tier and run replicas of python worker.py against the initialized database. Budget database connections across both tiers. Workers hold a row lock during tool execution. Keep outbound timeouts bounded. Inspect cases with failures >= 5 before resetting failures and due for retry.

Email requires RESEND_API_KEY, MAIL_FROM and OUTREACH_RECIPIENTS (comma separated). The stop URL currently targets the Render domain. Use a continuously running worker for scheduled delivery.

## Verification

Run python -m unittest -v with TEST_DATABASE_URL pointing to a disposable PostgreSQL database. The integration test creates and removes an isolated schema. The simulation uses invented rewards and a fixed random seed. Measure actual results on a representative cohort before claiming better outcomes.
