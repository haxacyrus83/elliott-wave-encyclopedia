# Dukascopy tick archives → Google Drive

This isolated branch downloads the seven requested instruments (EURUSD, XAUUSD, BTCUSD, DOLLARIDXUSD, LIGHTCMDUSD, BRENTCMDUSD, USA30IDXUSD) for complete UTC days 2025-12-24 through 2026-12-23 (inclusive), without committing data to the public repository. All original hourly BI5 bodies are archived with per-hour status, elapsed time, tick count, size and SHA-256.

## Setup

1. Confirm normal access to Dukascopy after the temporary 429/503 restriction has expired. Do not use a different runner or source address to evade the provider's limit. The downloader stops at the first access error, redirect, 429/503 or transport error and never automatically retries provider requests.
2. In repository Settings → Secrets and variables → Actions, confirm that the repository secret `RCLONE_CONFIG_B64` is set. Its decoded configuration must contain the existing `gdrive:` remote. Never commit or print the secret, OAuth token, or rclone config. If missing, use the existing private rclone configuration and GitHub's encrypted secret UI.
3. Keep the Drive destination private. By default: `gdrive:DukascopyTickData/2025-12-24_to_2026-12-23`.
4. Edit `config/dukascopy-run.json` **on this branch only**. For a Drive-only authentication check, set `validation_only: true` and `confirmed_provider_ready: false`. To intentionally start downloads after normal provider access is restored, set `validation_only: false` and `confirmed_provider_ready: true`, then commit. The path-filtered push launches the workflow. No Main branch change is needed. The example file alone does not trigger a download.
5. The manual `workflow_dispatch` button requires the workflow to exist on the repository's default branch (GitHub's restriction). We intentionally leave Main unchanged; use the explicit branch-config commit above. For another batch, edit the config's `run_note` and commit only after the previous run stops and the provider is available.

## Data layout and coverage

- `daily/YYYY-MM-DD.zip`: seven markets, 168 scheduled hourly intervals, untouched hourly files and `manifest.json`.
- `partial/YYYY-MM-DD.zip`: restartable checkpoints saved every 14 resolved intervals, on time budget or network error. The next run validates stored hashes and tick counts and resumes incomplete days. Final daily archives are immutable; already completed dates are skipped. Partial checkpoints are retained.
- One active request, minimum ten seconds between starts. The user may increase delay, but not below ten seconds here. Requests use the certificate-verified Dukascopy HTTPS datafeed. No IP rotation, unknown redirect following, or automatic repetition after rate limits. This is a conservative public-source downloader; access is not guaranteed.
- The script stops after approximately five hours per execution to stay within the hosted job budget. Resume with another manually authorized config commit.
- HTTP 404 and empty responses are recorded separately; they are not proof that the market was closed. Audit gaps before backtesting. Price units differ by instrument; retain original raw integers and verify their scale before converting.
- No local Xray proxy is needed or configured in the GitHub-hosted workflow, but this workflow must not be used to circumvent a currently active provider block.

Official references: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows • https://rclone.org/commands/rclone_copyto/ • https://www.dukascopy.com/swiss/english/cfd/range-of-markets/
