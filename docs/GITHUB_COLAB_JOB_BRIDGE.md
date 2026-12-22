# GitHub ↔ Google Colab Job Bridge

## What this provides
- A Drive-backed queue with pending/, running/, completed/, and failed/ states, using atomic claim-by-rename.
- An allow-listed Colab worker for ops_cycle, dataset_export, and market_analysis_csv.
- Lease recovery for jobs left running after a worker disconnects.
- Durable outputs and artifacts in mounted Google Drive.

## Important runtime boundary
GitHub Actions cannot start or keep a free Colab runtime alive. Actions validate and publish repository changes; a Colab notebook must be started by the account owner and remain connected while polling. This is polling-based integration, not a 24/7 service.

## One-time Colab setup
Open notebooks/04_github_colab_job_worker.ipynb in Colab and run its setup cell. It mounts Drive, checks out feature/colab-hybrid-agent-bootstrap, installs the repository in editable mode, and creates MyDrive/ElliottWaveResearch/{pending,running,completed,failed,inbox,store}.

## Submit jobs
Use DriveJobQueue(DRIVE_ROOT).enqueue('ops_cycle', {'run_unittest': False}) or enqueue('dataset_export', {}). For market data, upload a CSV directly into DRIVE_ROOT/inbox/ and enqueue('market_analysis_csv', {'filename': 'EURUSD_1d.csv', 'metadata': {'instrument': 'EURUSD', 'timeframe': '1d'}, 'threshold_pct': 6.0}). CSV schema is validated by tools.data_adapter. Never place credentials or arbitrary Python in job payloads.

## Start the worker
Run the worker cell in notebook 04. It polls, claims one job at a time, executes only the three allow-listed job types, and writes status/result JSON to Drive. MAX_JOBS can bound a run; None polls until runtime disconnects.

## GitHub Actions relationship
The existing workflow remains the code-quality gate. A green Actions run validates code but does not execute Colab jobs. Colab checks out the feature branch when its notebook starts; rerun setup after a new commit to update worker code.

## Operational safety
- Keep main untouched; use the feature branch until PR review.
- Use trusted CSV inputs and allow-listed job types only.
- Drive is persistent storage, not a transactional database. Atomic rename is intended for one active worker; do not run multiple workers against one queue.
- Failed jobs are recorded in failed/; inspect errors before re-enqueueing.
- These infrastructure jobs do not train or fine-tune a model.
