# Controlled-pilot data layer

Custodian's existing SQLite database remains the default local-demo backend. This optional
pilot layer adds a loopback-only PostgreSQL database for durable records and Redis for
short-lived live telemetry. It does not enable live capture, Kafka, external access, or
change the current demo-login behaviour.

```text
Custodian API
  ├─ PostgreSQL: users, captures, flow summaries, alerts, checkpoints, event history and exports
  └─ Redis: latest replay status and bounded recent-event cache (TTL only, no raw packet payload)
```

## Safety boundaries

- Docker publishes PostgreSQL and Redis only on `127.0.0.1`; they are not reachable by other
  devices on the LAN.
- The application rejects PostgreSQL/Redis configuration whose hostname is not `127.0.0.1`,
  `localhost`, or `::1`.
- Redis is non-durable and expires cached telemetry after the configured TTL. It is not used for
  model artifacts, raw captures, packet payloads, or credentials.
- If Redis fails, passive replay continues using the in-process event hub and durable storage.
- If PostgreSQL is not selected, the current SQLite configuration continues unchanged.

## One-time pilot setup

Install the optional Python drivers in the existing virtual environment:

```powershell
& '.\.venv\Scripts\python.exe' -m pip install -e '.[pilot]'
Copy-Item .env.pilot.example .env.pilot
Copy-Item configs\storage.pilot.example.yaml configs\storage.local.yaml
Copy-Item configs\redis.pilot.example.yaml configs\redis.local.yaml
```

Edit `.env.pilot` and replace `POSTGRES_PASSWORD` with a unique local password. Do not commit it.
Start the two local services:

```powershell
docker compose --env-file .env.pilot -f docker-compose.pilot.yml up -d
```

For the current PowerShell session, select the pilot configuration and pass the PostgreSQL DSN
without storing it in Git:

```powershell
$env:CUSTODIAN_STORAGE_CONFIG = 'storage.local.yaml'
$env:CUSTODIAN_REDIS_CONFIG = 'redis.local.yaml'
$env:CUSTODIAN_POSTGRES_DSN = 'postgresql://custodian_pilot:YOUR_PASSWORD@127.0.0.1:5432/custodian_pilot'
```

Then start Custodian normally. The readiness endpoint reports both the durable database and
`redis_live_state`. Stop the data services when the pilot is over:

```powershell
docker compose --env-file .env.pilot -f docker-compose.pilot.yml down
```

Use `down -v` only when you intentionally want to permanently delete pilot database data.

## Rollback

Remove the three environment variables or open a new terminal. Custodian immediately returns to
the version-controlled SQLite configuration. No model, capture, login, or runtime-processing code
needs to change for that rollback.
