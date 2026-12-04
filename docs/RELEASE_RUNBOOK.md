# MediFair release and rollback runbook

## Verify an ordinary release

1. Record the exact PR head and the currently working production release
   (version, full commit and expected upload mode). Do not merge until the
   required push CI, pull-request CI and Vercel status are all green for that
   head. Verify the merged tree is the tested tree.
2. After the deployment has switched, run from the repository root:

   ```sh
   python scripts/release_smoke.py --commit <full-production-commit> --version <version>
   ```

   Use `--expect-uploads paused`, `enabled` or `unconfigured` when the state
   has independently been set or recorded. The check verifies the exact commit,
   version, disabled price gate, HTML capture version and fictional arithmetic.
   It never opens a real bill, calls OCR, checks provider uptime or changes
   configuration. The output omits raw responses. A mismatch exits non-zero.
3. Also open the live Capture page and check the change with a fictional
   fixture. Do not send a real bill, test account or credential. Record the
   CI runs, exact production commit, smoke result and any browser limits.
   The script does not check the visual browser state, real devices, provider
   retention, verified prices or continuous uptime.

If an endpoint check reports a connection failure, independently verify the
site before treating it as a production incident. Do not log bill requests,
headers containing credentials, images, raw transcripts or private identifiers.

## When a release breaks

Confirm the regression using a clean browser and a non-sensitive signal, such
as the failing endpoint, status category and release commit. Record that and
the last known-good deployment. Do not run automatic rollback from this
runbook. A maintainer with production access should choose a tested rollback
target and verify that its settings do not re-enable a paused upload or undo
an important privacy or correctness fix.

Vercel's [Instant Rollback instructions](https://vercel.com/docs/instant-rollback)
explain eligibility, the affected domains and how to restore production
auto-assignment afterward. Rollback reuses a prior deployment's settings,
not the current project settings. Verify the intended old commit and version
using the same smoke check; check its expected upload mode as well. Before
returning to the normal release flow, confirm a tested corrected deployment
is serving the intended domain and automatic deployment assignment is back on.

If only OCR needs to stop, the documented `MEDIFAIR_UPLOADS_DISABLED=1`
switch is an alternative to rolling back unrelated bill review changes.
Set it only on the intended environment and redeploy; confirm the effective
mode with `--expect-uploads paused`. Never test the switch with a real bill.

This records the operating procedure. It does not certify that a production
rollback or sustained uptime monitoring has been exercised.
