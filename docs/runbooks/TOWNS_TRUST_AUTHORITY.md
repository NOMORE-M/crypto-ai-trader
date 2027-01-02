# TOWNS evidence-runner trust authority (owner-operated)

Status: implementation contract for TOWNS-TRUST-001. **The TOWNS runner remains
HARD-LOCKED.** This document describes the signed file contract and the
separate owner provisioning/enrolment gate. It is not permission to provision
the host, generate a key, create manifests, fetch market data, or invoke the
runner during the implementation task.

The runner must deny when any authority item is missing, malformed, unreadable,
expired, revoked, mismatched, or uncertain. It does not create authority files
or directories. It never stores or reads the private signing key.

## Trust boundaries and files

The owner controls one offline Ed25519 root key. The public key is copied to
the protected host authority area; the private key remains offline and outside
the repository and runner host. Its SHA-256 fingerprint is pinned separately
on the runner host, out-of-band from the checkout and the authority directory.

| Location | Owner and mode | Purpose |
|---|---|---|
| `/etc/crypto-ai-trader/` | `root:crypto-ai-trader`, `0750` | Out-of-band pin directory; not writable by the runner group |
| `/etc/crypto-ai-trader/evidence-root.pin` | `root:crypto-ai-trader`, `0440` | Owner-pinned root fingerprint, trust epoch and metadata version |
| `/var/lib/crypto-ai-trader/` | `root:crypto-ai-trader`, `0750` | Parent of the authority directory |
| `/var/lib/crypto-ai-trader/evidence-authority/` | `root:crypto-ai-trader`, `0750` | Read-only-to-runner trust and STOP boundary |
| `root.dsse.json` | `root:crypto-ai-trader`, `0440` | Signed public root metadata |
| `data-readiness.dsse.json` | `root:crypto-ai-trader`, `0440` | Signed permission for the exact admitted cohort and interval |
| `task-authorization.dsse.json` | `root:crypto-ai-trader`, `0440` | Distinct one-run permit |
| `STOP` | Owner-controlled; when present it is never runner-writable | Persistent emergency latch; presence means STOP |
| `nonce-ledger.jsonl` | `root:crypto-ai-trader`, `0660`, filesystem append-only flag | Durable, exclusive one-shot nonce claims |

The runner account is in the crypto-ai-trader group to read the pin,
authority metadata, attestations and STOP state. The runner must not be able
to create, replace, edit, delete or clear the directory, pin, root metadata,
attestations or STOP latch. It has access only to the separate nonce ledger's
constrained append/claim path. The append-only filesystem flag is mandatory;
if the filesystem cannot report and enforce it, the runner denies execution.
There is no SQLite, WAL/SHM or trading-database use.

The parent directories are security boundaries too. The verifier rejects
symlinks and checks that both the authority directory and its parent, plus
the out-of-band pin directory, are owned by the approved OS owner/group and
have the exact 0750 mode. Trust files and the pin must be regular, no-follow
files with exact 0440 mode. The nonce ledger must be a regular no-follow
file with exact 0660 mode and the append-only flag.

## Out-of-band pin

The pin is JSON with exactly these fields:

- schema_version: 1
- repository: NOMORE-M/crypto-ai-trader
- root_fingerprint_sha256: lowercase SHA-256 of the raw 32-byte Ed25519 public key
- pinned_trust_epoch: positive integer
- pinned_metadata_version: positive integer

The code requires the root metadata epoch and version to match the owner-pinned
values exactly. Rotation/recovery requires out-of-band pin replacement after
the owner verifies a replacement key fingerprint. A checkout, environment
variable, manifest field, key ID string or GitHub issue status cannot change
the pin.

## DSSE statements

All signed files are DSSE v1 envelopes. The envelope has exactly
payloadType, base64 payload, and signatures; exactly one signature is
accepted. The signature key ID is sha256:<fingerprint>. DSSE signatures cover
the DSSE pre-authentication encoding of the payload type and payload bytes.
Payload JSON rejects duplicate keys and unexpected fields.

### Root metadata

root.dsse.json uses payload type
application/vnd.crypto-ai-trader.evidence-root.v1+json. The signed payload
contains exactly:

- schema_version: 1, repository, issuer: owner, key_id
- public_key_b64 (raw 32-byte Ed25519 public key)
- trust_epoch, version
- revoked_key_ids (unique key IDs)
- issued_at_utc, expires_at_utc

The root envelope is self-signed, but the public key is trusted only because
its fingerprint matches the separate owner-pinned pin file. Root metadata is
time-bounded (maximum 366 days). A revoked or mismatched root, stale epoch or
version, invalid signature, or uncertain clock denies the run.

### Data-readiness acceptance

data-readiness.dsse.json uses payload type
application/vnd.crypto-ai-trader.data-readiness.v1+json. It is a distinct
signed statement and contains exactly:

- schema_version: 1, statement_type: data-readiness, issuer,
  trust_epoch, repository
- issue_94: number 94, status ACCEPTED, decision_reference
- cohort_decision: issue_number 94, status APPROVED, reference,
  population_id
- interval: exact start_utc, end_utc
- cohort_manifest_sha256, evidence_sha256
- issued_at_utc, expires_at_utc

The separate cohort approval references the exact population decision on #94. The readiness statement binds the exact cohort manifest digest, the source
evidence digest and the exact price-basis/feature interval. A closed issue
alone is not permission, and a signed readiness statement does not authorize
a particular run. The current repository issue #94 is OPEN / NOT ACCEPTED and
there is no admitted cohort; therefore no valid readiness statement exists
for the current state. This task does not change that fact.

Readiness statements have a maximum 30-day lifetime. The start/end values
must exactly equal the task request. The same digest must appear in the task
authorization.

### One-run task authorization

task-authorization.dsse.json uses payload type
application/vnd.crypto-ai-trader.task-authorization.v1+json. It is separate
from readiness and contains exactly:

- schema_version: 1, statement_type: task-authorization, issuer,
  trust_epoch, repository
- issue_number: 376, case_id: towns-case
- runner_commit_sha (exact checked-out commit)
- cohort_manifest_sha256, forecast_manifest_sha256
- start_utc, end_utc, max_symbols
- audience: crypto-ai-trader/towns-evidence-runner
- permitted_operation: read_public_spot_klines_and_evaluate
- nonce_ledger_head_sha256 (the exact current ledger-chain head)
- canonical UUIDv4 nonce
- issued_at_utc, expires_at_utc

Task authorizations have a maximum 15-minute lifetime. The issuer, audience,
operation, repository, exact runner commit, case, interval, symbol ceiling,
manifest digests and current nonce-ledger head are all checked. A task
authorization cannot be replayed or carried to a different commit or request.

## Nonce ledger and rollback handling

nonce-ledger.jsonl must already exist; application/runner startup never
creates it. An empty initial ledger has head SHA-256 equal to 64 zeroes. Each
claim appends one canonical JSON record with the nonce, task-envelope digest,
trust epoch, UTC claim time, previous record digest and this record digest.
The verifier:

1. acquires an exclusive file lock;
2. validates every record and the complete previous-hash chain;
3. compares the current chain head with the head signed into the task permit;
4. rejects an already-consumed nonce;
5. appends exactly one record and calls fsync before creating a run permit.

Concurrent claims serialize; at most one authorization for a given nonce and
ledger head can succeed. A later owner-issued task must name the newly advanced ledger head.
The signed head checkpoint detects rollback to a prefix older than the head
named in the task authorization. It does **not** by itself detect a bit-for-bit
restore of the exact predecessor prefix to which a still-unexpired task was
signed, especially if that task envelope is restored together with the ledger.
This is an inherent limit of file-only local state, not a claim that a hash
chain is a hardware monotonic counter. Missing, corrupt, truncated, malformed
or mismatched ledger state denies execution.

**Owner provisioning must resolve this rollback boundary before any real run.**
The authority directory must live on a durable host-local volume excluded from
rollback-capable VM snapshots/backups, or the owner must supply a separately
protected monotonic external anchor. Do not back up and restore the one-run
task envelope with a matching pre-consumption ledger prefix. If no reliable
non-rollbackable storage/anchor is available, TOWNS remains hard-locked.

After any host restore/rebuild or uncertain rollback, the owner must assert
STOP using privileged local access, withhold/remove all prior task
authorizations, and verify the trust epoch and nonce history before recovery.
If continuity cannot be established, keep STOP asserted, rotate the trust
epoch/key as required, invalidate old attestations, establish a fresh ledger
authority state, and issue new readiness/task statements only after recovery
is verified. The runner cannot autonomously prove that an entire filesystem
snapshot has not restored both sides of a previous one-shot claim.

## Emergency STOP

STOP is an independent owner-controlled latch; it does not depend on the
signing key. Presence of any object at the STOP path means STOP. A malformed,
unreadable, symlinked or ambiguous STOP state also denies. Absence is the only
clear state, but only the owner can remove the latch through privileged local
OS access; the runner has no write or clear path.

STOP is checked before argument processing, authority/manifest access, adapter
construction, network requests, output-directory creation, report writes and
at subsequent safe checkpoints. It overrides a valid, unexpired readiness
statement, task statement and unused nonce. It persists on the protected
host-local filesystem across process restarts and reboot.

If the offline key is lost or suspected compromised, the owner asserts STOP
without the key, creates a replacement offline key, verifies its fingerprint
out-of-band, increments the trust epoch and metadata version, revokes the old
key, invalidates all old attestations, establishes a fresh nonce-ledger
checkpoint and publishes fresh statements. STOP is cleared only as the final
owner action after all verification is complete.

## Verification sequence and current hard lock

The runner order is:

1. Check STOP and protected directory state.
2. Validate the out-of-band pin and signed root metadata (key, epoch, version,
   expiry, revocation).
3. Verify both DSSE signatures and exact statement schemas/scopes.
4. Compare exact runner/request scope, before reading manifests.
5. Read only the two manifest files under data/research/ and compute their
   SHA-256 digests.
6. Compare the signed digests and nonce-ledger checkpoint; exclusively consume
   the one-shot nonce and fsync.
7. Only then may the runner construct the Binance public adapter, request
   public Spot klines, create output directories or write reports. Recheck STOP
   and the consumed permit at every side-effect checkpoint.

The code fails closed when the authority directory, parent directory, pin,
trust files, attestations, STOP state or nonce ledger is absent or unsafe.
Legacy EVIDENCE=ON, ISSUE_94_ACCEPTED=ON, unsigned manifest approval claims,
timestamps and arbitrary issuer strings are never authorization.

**This implementation does not unlock TOWNS.** After code/tests are reviewed,
merged and exact-head owner-VM validated, the owner still separately performs
host provisioning, offline key enrolment, out-of-band fingerprint pinning,
permission/backup verification and issuance of both required signed
statements. Issue #94 must independently reach its accepted state for the
exact cohort and interval. Only then may the owner decide whether to authorize
a particular run. No capture, data replay, training, calibration, evaluation,
promotion, testnet or live trading is implied by this code change.
