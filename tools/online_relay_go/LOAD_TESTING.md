# Reproduce the TLS presence load test

The test starts a separate relay process and a separate load-generator process.
It creates a temporary local CA/certificate, verifies the CA and `localhost`
hostname, and removes the keys on exit. It does not contact a public service.
Requirements are a Linux host, Go 1.23 or newer, Python 3.11 or newer, and the
OpenSSL CLI. CPU/RSS instrumentation uses Linux process information and POSIX
resource limits.

From the repository root:

```sh
cd tools/online_relay_go
go build -o /tmp/emerald-relay-go .
go build -o /tmp/emerald-load-go ./cmd/load
cd ../..
python3 tools/online_relay_go/load_test.py \
  --backend go --go-binary /tmp/emerald-relay-go \
  --generator go --go-load-binary /tmp/emerald-load-go \
  --clients 1000 --duration 20 --publish-hz 10 --layout dense \
  --output /tmp/emerald-load-1000.json
```

Repeat with `--clients 5000 --duration 30` for the larger case. Start with
`--clients 100` when checking a new environment. The same orchestrator can run
the Python reference using `--backend python`, or the original Python bots
using `--generator python`. Those variants are labeled in the report; their
publisher timing and CPU costs differ, so compare the generator labels too.

The Go generator uses one receiver per TLS connection and 16 persistent writer
groups. Each group publishes at 10 Hz by default, matching the native client's
maximum changing-state rate; group clocks are staggered evenly across 100 ms.
Use `--publish-hz 5` to reproduce the earlier baseline, with phases across
200 ms. Dense layout puts everyone on one map in an 8×8-tile square, with
positions and directions changing on each update. `spread` distributes users
on an 8-tile grid, while `maps` divides them among 100 maps. The relay's normal
frame, message, queue and 40-neighbor limits stay enabled. Only room/connection
capacity and the single loopback IP's admission budgets are raised explicitly.

Every received frame, snapshot field, membership transition and sequence is
validated. Age samples use the exact source ID and sequence to find a send
timestamp in a bounded 64-entry atomic ring, then subtract it from the
receiver's monotonic clock. The generator samples one entry from every eighth
batch; sampled source/destination pairs also measure update intervals. Reports
retain at most 100,000 observations per sample stream, replacing the oldest
when full. Percentiles describe those retained samples rather than every
update in the run. Errors and missing
timestamp mappings during warmup remain failures after the measurement reset.

JSON separates connectivity/safety from cadence. A passing cadence requires
publication at least 90% of the configured input rate (9 Hz at the 10 Hz
default), plus relay state-tick and sampled receive rates at least 4.5 Hz
against the 5 Hz output target. The process exits unsuccessfully if either category fails.
The report includes requested and actual duration, age percentiles, current
membership, queue/view maxima, server and generator CPU/RSS, and source/binary
hashes. Go's tick-lateness metric and Python's event-loop lag have different
definitions; they are labeled accordingly.

A successful run proves behavior on that host and loopback workload. Server
and bots share its CPU quota and memory; it does not establish internet latency,
deployment capacity, or physical 3DS performance.

The generator can also test an already-running TLS relay directly:

```sh
/tmp/emerald-load-go --address 127.0.0.1:24873 \
  --ca /path/to/trusted-ca.pem --server-name localhost \
  --clients 1000 --publish-hz 10 --warmup 3s --duration 20s --output /tmp/load.json
```

That relay must have suitable explicit loopback admission/capacity settings.
`--control-stdin` is a local process-control interface used by the orchestrator;
it creates no HTTP or network administration endpoint.
