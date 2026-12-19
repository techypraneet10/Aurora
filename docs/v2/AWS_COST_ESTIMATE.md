# AURORA V2 — AWS Staging Cost Estimate

> **Important:** Estimates below are approximate US-East (`us-east-1`) on-demand reference rates and do **not** assume AWS Free Tier eligibility. Actual billing depends on AWS region, EBS snapshots, and data transfer.

| Resource | Specification | Est. Monthly Cost (USD) |
|---|---|---:|
| **EC2 Compute** | `t3.medium` on-demand (~730 hrs/mo @ ~$0.0416/hr) | ~$30.37 |
| **EBS Persistent Storage** | `30 GB` `gp3` volume (~$0.08/GB-mo) | ~$2.40 |
| **EBS Snapshots / Backups** | `~10 GB` compressed `pg_dump` / EBS snapshots | ~$0.50 |
| **Egress / Networking** | Low staging traffic (< 10 GB/mo) | ~$0.90 |
| **Gemini API** | `gemini-3.5-flash-lite` (pay-as-you-go or quota-capped) | Usage-based (~$0.014 per 60-case eval) |
| **Total Estimated Staging** | | **~$34.17 / month + API usage** |

## Teardown Procedure
1. Run `docker compose -f docker-compose.prod.yml down` (add `-v` only after exporting any needed backups).
2. Terminate the EC2 instance and delete unattached EBS volumes/snapshots in AWS Console/CLI.
3. Configure an AWS Budgets alert (e.g., `$50/month` threshold) before provisioning.
