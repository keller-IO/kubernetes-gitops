# vmalert query bursts can exceed VMSingle's short queue

On 2026-11-29, vmalert recorded 22 HTTP 429 query failures at once and 326
execution errors over 24 hours (including old pods); there were none in the
last six hours. VMSingle was using its defaults: eight concurrent search
requests and a 10-second maximum queue duration. Its memory use was about
1.3 GiB of a 2 GiB limit.

The evidence points to a temporary query burst reaching the queue timeout,
not sustained memory pressure. VMSingle now allows queued searches up to 30
seconds through `vmsingle.spec.extraArgs.search.maxQueueDuration`. Concurrency
and memory limits remain unchanged because raising concurrency can increase
memory use. For future bursts, inspect
`vmalert_execution_errors_total` and VMSingle resource usage together; an old
24-hour counter alone does not show whether failures are ongoing.

There is no CI guardrail: the failure was a runtime load condition, and
hard-coding the chosen queue duration would not prove that queries are healthy.
The corresponding live snapshot is in the
[cluster inspection report](../runbooks/cluster-inspection-2026-11-30.md).
