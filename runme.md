# Run PfotenRegister

Run all commands from this folder:

```bash
cd PfotenRegister
```

## Start the app

Development database:

```bash
uv run dotenv -f config_dev.env run -- python run.py
```

TTOS database:

```bash
uv run dotenv -f config_ttos.env run -- python run.py
```

The app starts at:

```text
http://127.0.0.1:5000
```

## Public annual retrospective

Each food bank has its own German-language retrospective at
`https://<food-bank>.pfotenregister.com/wrapped2026`. No login or API token is
required. The route uses only the database and organization name configured for
the current deployment; it does not combine data across food banks or take a
tenant identifier from the URL. No additional hostname or DNS setup is needed
for existing deployments.

The standalone page includes 2026 food/accessory entry totals, distinct reached
households, registered animals in those households (dogs, cats, other), monthly
food entry counts, days with recorded distributions and newly created guest
profiles. It excludes names, codes, guest numbers, contact details, free text,
locations, medical and payment data. The main application remains protected.

The period ends at today's date in Europe/Berlin or 31 December 2026, whichever
is earlier. Future-dated entries are excluded. Before year-end it is labeled a
provisional retrospective; afterwards its reporting period remains 2026. Totals
reflect the records currently stored, not an immutable historical snapshot.
Animal counts describe registered profiles, not verified individual deliveries;
distribution counts are entries, not food weights or quantities. The page shows
an honest empty state when no distributions have been recorded.

Charts, icons, styles and scripts are served locally with no analytics or
third-party font/chart requests. Reduced-motion preferences are respected, and
the content remains readable without JavaScript. Share controls share only the
public page URL. Public failures return a generic 503 without database details.

No database migration or new dependency is required. Deploy the updated image
for each food bank where the page should be available. Test with:

```bash
uv run pytest tests/integration/test_wrapped2026.py
```

## Guest status API (draft)

`POST /api/v1/guest-status` accepts
`{"code": "GUEST-CODE", "guest_number": "000123"}` and requires an independent
bearer token. Browser login does not grant API access. `code` refers to `Guest.id`
and `guest_number` to `Guest.number` (the displayed guest number). Both must match
the same guest. Send both as strings to preserve leading zeros; surrounding
whitespace is ignored.

Compatibility change: code-only requests now return HTTP 400. Calling
applications must also supply `guest_number`.

Generate a token and its SHA-256 hash locally:

```bash
python - <<'PY'
import hashlib
import secrets

token = secrets.token_urlsafe(32)
print("Client token (store securely):", token)
print("GUEST_STATUS_API_TOKEN_SHA256=" + hashlib.sha256(token.encode()).hexdigest())
PY
```

Store only `GUEST_STATUS_API_TOKEN_SHA256` in the server environment or the
selected, untracked `config_*.env` file and restart the application. Store the
original token in the calling application's server-side secret configuration.
Use HTTPS outside local development; keep tokens out of frontend code and logs.
An unset or malformed hash disables access with HTTP 503. Replace the configured
hash and restart all instances to rotate or revoke a token. This draft supports
one integration token and has no rate limiting or database migration.

For a partial rollout, omit this variable on services that should not expose the
API yet. Application startup, health checks, browser login and guest management
continue to work; only the guest status API returns HTTP 503. Set the hash only
on the Cloud Run services where the API should be enabled.

Example with `GUEST_STATUS_API_TOKEN` set in the calling shell:

```bash
curl --request POST https://your-pfotenregister-host/api/v1/guest-status \
  --header "Authorization: Bearer ${GUEST_STATUS_API_TOKEN}" \
  --header 'Content-Type: application/json' \
  --data '{"code":"GUEST-CODE","guest_number":"000123"}'
```

Responses contain only `exists` and `active`:

| Guest | JSON response |
| --- | --- |
| Matching code and number, active | `{"exists":true,"active":true}` |
| Matching code and number, inactive or staging | `{"exists":true,"active":false}` |
| Unknown code or mismatching number | `{"exists":false,"active":null}` |

`exists` confirms the combination, not the code alone. Incorrect combinations
return the same response without revealing which identifier was correct. No
guest number, code or personal details are returned.

These results use HTTP 200. Missing/invalid tokens return 401 with a bearer
challenge; invalid JSON or a missing, empty, non-string, or overlong identifier
returns 400. Each identifier may contain up to 255 characters after trimming. Responses use
`Cache-Control: no-store`. Errors contain a German `error` message; internal
exception details are not returned.

Run the API tests:

```bash
uv run pytest tests/integration/test_guest_status_api.py
```

## Database migrations

Check the current migration state:

```bash
uv run dotenv -f config_dev.env run -- alembic current
uv run dotenv -f config_ttos.env run -- alembic current
```

Apply migrations:

```bash
uv run dotenv -f config_dev.env run -- alembic upgrade head
uv run dotenv -f config_ttos.env run -- alembic upgrade head
```

Create a new migration:

```bash
uv run dotenv -f config_dev.env run -- alembic revision -m "describe_change"
```

Note: `alembic.ini` still contains the migration database URL. Check it before running migrations against TTOS, because yes, databases enjoy consequences.

## Tests

Run the test suite:

```bash
uv run pytest
```

Run only unit tests:

```bash
uv run pytest tests/unit
```

Run a specific test file:

```bash
uv run pytest tests/unit/test_reports.py
```
