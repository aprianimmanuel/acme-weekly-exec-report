# CI

**Status: workflow on `main`; the `data-build` job is off until you create two secrets and set one variable.** I did not create any secret. The commands are below; run them yourself.

## What runs

On every push and pull request (one concurrency group per branch or PR):

| Job | Needs data? | Runs |
|---|---|---|
| `static` | no | `make lint`, `make pytest` (unit tests run on a small fixture DuckDB; the integration tests skip because no KPI layer is present) |
| `data-build` | yes (two private repos) | clone `acme-rewards-data` and `acme-kpi-layer` with read-only deploy keys, `make gen` in the data repo, `make setup` + `make build` in the KPI layer (the same route as that repo's own CI), then `make qa` here with `ACME_KPI_DB` pointing at the built DuckDB, so the integration tests reconcile the report to the `rpt_*` tables and to `truth.json` |

`data-build` runs only when the repository variable `ENABLE_DATA_BUILD` is `true`, after `static` passes, and is skipped for fork pull requests and Dependabot runs (no secrets there).

Hardening, same as the KPI layer: `permissions: contents: read`, `persist-credentials: false`, job timeouts, no `pull_request_target`. Actions are pinned to commit SHAs with the version as a trailing comment (`actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.3.3; each SHA checked against its tag with `gh api repos/<owner>/<repo>/git/ref/tags/<tag>`). Dependabot proposes bumps weekly. The runner image is `ubuntu-26.04`, not `ubuntu-latest`. **Nothing is uploaded**: no artifacts. Deploy keys are written to a `0600` file only during their clone. GitHub's SSH host key is written into the workflow, so there is no trust-on-first-use scan.

## Secrets to create (a deploy key belongs to one repo, so there are two)

`ACME_DATA_DEPLOY_KEY` (read-only key on `acme-rewards-data`) and `ACME_KPI_DEPLOY_KEY` (read-only key on `acme-kpi-layer`), both stored as secrets of THIS repo.

```bash
# 1. two key pairs used for nothing else, no passphrase, outside any repo
ssh-keygen -t ed25519 -N "" -C "acme-weekly-exec-report CI data (read-only)" -f ~/acme_data_deploy_key
ssh-keygen -t ed25519 -N "" -C "acme-weekly-exec-report CI kpi (read-only)" -f ~/acme_kpi_deploy_key

# 2. the public halves become READ-ONLY deploy keys (gh adds them read-only by default)
gh repo deploy-key add ~/acme_data_deploy_key.pub --repo aprianimmanuel/acme-rewards-data --title "weekly-exec-report CI (read-only)"
gh repo deploy-key add ~/acme_kpi_deploy_key.pub  --repo aprianimmanuel/acme-kpi-layer   --title "weekly-exec-report CI (read-only)"

# 3. the private halves become secrets of THIS repo
gh secret set ACME_DATA_DEPLOY_KEY --repo aprianimmanuel/acme-weekly-exec-report < ~/acme_data_deploy_key
gh secret set ACME_KPI_DEPLOY_KEY  --repo aprianimmanuel/acme-weekly-exec-report < ~/acme_kpi_deploy_key

# 4. delete the local copies
shred -u ~/acme_data_deploy_key ~/acme_data_deploy_key.pub ~/acme_kpi_deploy_key ~/acme_kpi_deploy_key.pub

# 5. switch the job on
gh variable set ENABLE_DATA_BUILD --body true --repo aprianimmanuel/acme-weekly-exec-report
```

Check in the browser that both deploy keys show "Read-only". Rotate by repeating the steps and deleting the old keys.

**Dependency to resolve first.** `acme-kpi-layer`'s own CI (and its `docs/CI.md`) lives on the unmerged branch `ci-draft`, not on `main`. This workflow does not need it: it only runs `make setup` and `make build` of `main`.

## Not in CI

- **`make scan`**: its denylist is kept outside the repository on purpose. Run it locally before every commit and push.
- **A real email send**: never. Real SMTP is opt-in by environment on a person's machine, see the README.
- **CD**: this builds a report from a synthetic dataset; there is no deploy.
