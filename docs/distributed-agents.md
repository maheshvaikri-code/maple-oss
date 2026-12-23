# Verify distributed MAPLE messaging

Use this check to distinguish a local agent exchange from traffic routed
through a NATS cluster. Both servers below bind only to loopback. The test
uses four processes on one computer and requires NATS Server on your PATH.
The local verification used NATS Server 2.10.29.

## Start two brokers

Run each command in a separate terminal. The second server connects to
the first server's route port. Agent processes use the client ports.

```sh
nats-server -a 127.0.0.1 -p 24225 --cluster nats://127.0.0.1:26225 --cluster_name maple-test --name west
```

```sh
nats-server -a 127.0.0.1 -p 24226 --cluster nats://127.0.0.1:26226 --routes nats://127.0.0.1:26225 --cluster_name maple-test --name east
```

Check the server logs for `Route connection created`. Use a disposable
local cluster. These commands provide no broker authentication or encryption.

## Exchange messages

From the repository root, install the optional NATS driver in the Python
environment used by both terminals.

```sh
python -m pip install -e '.[nats]'
```

Start the worker on west.

```sh
MAPLE_NATS_URL=nats://127.0.0.1:24225 python -m examples.distributed_agents worker
```

Start the requester on east.

```sh
MAPLE_NATS_URL=nats://127.0.0.1:24226 python -m examples.distributed_agents requester
```

The requester verifies the reply type, sender, recipient, correlation ID
and payload before printing `echo-worker replied: Hello, MAPLE!`. Press
Enter to stop the worker, then stop the local servers with Ctrl+C.

## Move the agents to different machines

Use an existing protected NATS service or routed cluster. Give each host
the same checkout, the optional driver and its reachable MAPLE_NATS_URL.
Keep loopback addresses only when each host has a local broker or tunnel.
Use trusted peers and unique IDs. Restrict broker access to the participants.
They need to subscribe to their own `maple.agent.<id>`, publish to intended
peers, announce on `maple.presence.<id>` and read `maple.presence.>`.
Protect broker credentials and keep them out of shell history and logs.
The agent registry, handler state and pending requests stay in each process.

## Diagnose a timeout

Check that both processes are running, IDs match, and the two servers can
route both message and presence subjects. A timeout can follow successful
execution on the worker. Check application state before retrying. Core
NATS provides no durable backlog here. For a stopped caller, start a fresh
agent and use a new correlation ID.

### Queued messages

After handing a message to the NATS broker, leave its envelope and nested
payload unchanged. The bounded process queue retains references until
delivery. Use a new message for each send. Local acceptance does not
guarantee delivery after process loss. Restrict subjects with broker ACLs.

### Shutdown and restart

Let the NATS driver handle temporary outages. Calling connect while the
driver is retrying returns a connection error. Once the driver has closed,
connect can start a new client. Serialize explicit shutdown and startup.
The async broker retains queued sends and requested agent subscriptions
in memory for a fresh connection under the same identity. Failed or cancelled
subscription setup leaves queued sends pending. Recreate topic subscriptions
after an explicit disconnect. Explicitly closing the synchronous wrapper also
stops its event loop, so create a new wrapper for a new session. See the
[restart checks](qa/nats-reconnect.md).
