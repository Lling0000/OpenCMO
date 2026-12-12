# Production chat regression

The scheduled and manual checks target the fixed production API. They **create chat sessions and use model quota**. Use the dedicated regression project, with access to the configured models. Confirm the project ID before enabling a new deployment.

Configure exactly one login method in the repository responsible for scheduled tests. A reusable workflow caller must pass the selected secrets explicitly. Never place credentials in dispatch inputs, logs or issues.

- **Session-based production.** Use a verified, dedicated non-admin account with access to an isolated test project and a model quota. Store its email and password in Actions secrets `OPENCMO_REGRESSION_EMAIL` and `OPENCMO_REGRESSION_PASSWORD`. Set the Actions variable `OPENCMO_REGRESSION_PROJECT_ID` for scheduled runs. Check the explicit project input when dispatching manually. The client signs in once at the fixed HTTPS origin, checks the session, runs the cases and signs out. Redirects are refused. Do not use your personal account.
- **Installations already using the legacy workspace token.** Supply only `OPENCMO_WEB_TOKEN`. It is privileged. Do not enable a deployment-wide token just to run this check.

If multiple repositories target the same deployment, coordinate schedules so only one runs the paid test set. Missing or mixed credentials fail before any network call. The client never automatically retries a chat POST.

| Result | Action |
| --- | --- |
| `authentication_not_configured` | No requests sent. Ask the maintainer to check secret availability for this workflow. |
| `invalid_auth_configuration` | Use the two account secrets together, or the legacy secret alone. |
| `login_http_401` / `login_session_missing` | Verify the dedicated test account and its email verification status. |
| `http_401` / `http_403` | Check token validity and project access. Remaining cases are marked as skipped. |
| `missing_done`, `empty_reply`, `stream_timeout`, `unexpected_agent` | Inspect the affected platform in the application. A successful HTTP response alone does not pass. |
| No summary or a setup failure | Inspect the failed step. Rerun only after addressing the error. |

A complete run requires all listed platforms to finish with the expected agent and a nonempty reply. The summary and JSONL artifact omit generated content, arbitrary server messages, and unknown agent names. Treat any partial artifact as incomplete.

Run the regression tests locally without contacting production:

```bash
PYTHONPATH=src python -m pytest -q tests/test_chat_platform_regression.py
```
