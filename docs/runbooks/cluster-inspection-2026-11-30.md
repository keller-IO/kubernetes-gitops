# Cluster inspection — 2026-11-30

Read-only snapshot of the cluster. Counts below describe the inspection time;
alert history is inferred from the `ALERTS` metric.

## Health

- 8/8 nodes and 47/47 Argo CD applications were healthy.
- 254 pods existed; there were no problematic Pending or Failed pods and no
  non-ready running pods. Completed Job pods are included in the count.
- 57/57 PVCs and PVs were bound; 52/52 volume attachments were present.
- For 50 claims, `du` and kubelet usage differed by no more than 5 MiB or 5%.
  Goloom and Paperless had `du` gaps.
- All 10 CNPG clusters had 2/2 instances Ready and exactly one active physical
  replication slot per primary, reserved with a 0 B retained WAL gap. This is
  not a measurement of full replica replay lag.
- The latest backups had completed, including Mastodon weekly on Nov 29.
  All 16 offsite and MariaDB backup jobs succeeded today. Backup contents were
  not restored as part of this inspection.
- 49/49 certificates were ready. No static local PVs were present.
- Direct Ceph backend health was not inspected.

## Alerts and services

The current firing alert was Watchdog. `max_over_time(ALERTS{alertstate="firing"}[48h])`
showed Watchdog, InfoInhibitor, and two ServiceDown series. ServiceDown alerts
for both Alertmanager endpoints fired Nov 29 from 06:17 to 06:19 UTC during a
rollout, then resolved. Alertmanager recorded four email notification
requests and zero reported failures; delivery was not independently proven.

vmalert had 22 simultaneous HTTP 429 query failures on Nov 29 at 21:57 UTC and
326 execution errors in 24 hours, including old pods; there were no errors in
the last six hours. VMSingle used the default eight concurrent searches and
10-second queue duration, with about 1.3 GiB used against a 2 GiB limit. The
queue duration is being raised to 30 seconds; concurrency and memory remain
unchanged. See the [learning](../learnings/vmalert-query-queue-429.md).

Netbox Valkey logged 1,145 slow AOF fsync messages in 48 hours and a readiness
timeout; it was currently 1/1 ready. Netbox app and worker logs had no queue
connection errors. Nextcloud phonebook had a transient HTTP 503.

## Limits

This is a point-in-time read-only inspection. Backup completion does not prove
restorability, and no restore was performed. The storage comparison had `du`
gaps for Goloom and Paperless. Ceph backend health was not directly checked.
Historical alert state was inferred from the `ALERTS` metric rather than a
complete alert event log.
