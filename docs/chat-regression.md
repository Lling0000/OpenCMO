# Production chat regression

The scheduled and manual checks target the fixed production API. They **create chat sessions and use model quota**. Use the dedicated regression project, with access to the configured models. Confirm the project ID before enabling a new deployment.

The workflow reads the Actions secret `OPENCMO_WEB_TOKEN`. A reusable workflow caller must pass the secret explicitly. The service must accept that workspace credential for the selected project. Treat the token as privileged. Do not put its value in dispatch inputs, logs, issues, or configuration files.

| Result | Action |
| --- | --- |
| `authentication_not_configured` | No requests sent. Ask the maintainer to check secret availability for this workflow. |
| `http_401` / `http_403` | Check token validity and project access. Remaining cases are marked as skipped. |
| `missing_done`, `empty_reply`, `stream_timeout`, `unexpected_agent` | Inspect the affected platform in the application. A successful HTTP response alone does not pass. |
| No summary or a setup failure | Inspect the failed step. Rerun only after addressing the error. |

A complete run requires all listed platforms to finish with the expected agent and a nonempty reply. The summary and JSONL artifact omit generated content, arbitrary server messages, and unknown agent names. Treat any partial artifact as incomplete.

Run the regression tests locally without contacting production:

```bash
PYTHONPATH=src python -m pytest -q tests/test_chat_platform_regression.py
```
