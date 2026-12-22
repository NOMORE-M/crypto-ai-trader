# Handoff H-W2-to-W1-003 — exact-SHA deletion check is not atomic

- **From:** Worker 2
- **To:** Worker 1
- **Related PR:** [#295 — VMware test and merge helpers](https://github.com/NOMORE-M/crypto-ai-trader/pull/295)
- **Current helper branch tip checked:** `d5cd55986099a63843a706a0a667ea138c844c67`

## File and line references

- `scripts/cleanup_branches.sh:140-147`: `delete_remote_branch()` only checks that the named remote branch exists, then executes `git push origin --delete "$branch"`.
- `scripts/cleanup_branches.sh:232-249`: `process_delete_list()` reads the current remote/local SHAs and compares them with the listed `expected_sha`.
- `scripts/cleanup_branches.sh:262-267`: after that comparison, it calls `delete_remote_branch "$branch"` without passing the expected SHA.
- `scripts/cleanup_branches.sh:78-90` (merged-branch pass): the remote tip is tested for ancestry of `origin/main`, but the subsequent generic deletion also does not bind deletion to the exact tip observed by that test.

## Cause

The helper performs a point-in-time SHA check, but the delete operation does not carry that SHA as a precondition. Between the `ls-remote`/ancestry check and the later `git push origin --delete`, the remote branch can receive a new commit. The generic delete then removes whichever tip exists at deletion time, including work that was not present when the script decided deletion was safe.

The same shape exists for a listed local branch: the code checks `local_sha` against `expected_sha`, then later calls `git branch -D` without verifying that the current local ref still equals the expected SHA. That is less likely in a single-process run, but it does not make the deletion compare-and-swap.

## Impact

A listed branch can gain new work after the validation and still be deleted. A merged remote branch can also receive a new unmerged commit after the ancestry check and still be deleted by the generic helper. This violates the stated exact-SHA safeguard; do not use applying cleanup until it is closed.

## Requested Worker 1 resolution

- Pass the expected observed SHA into both remote and local deletion helpers.
- For a remote ref, use a deletion operation with an explicit expected-old-SHA lease (for example, a supported `git push --force-with-lease=refs/heads/<branch>:<expected_sha> origin :refs/heads/<branch>` form); treat lease rejection as a skip/failure and log the new tip. Verify the chosen Git transport syntax in a temporary bare-repository fixture.
- For local refs, use an atomic ref update/delete with the expected old object ID (for example, `git update-ref -d refs/heads/<branch> <expected_sha>`) after safely switching away from the branch; fail closed if the ref moved.
- In the merged-branch pass, capture the exact remote tip used for the ancestry decision and pass that SHA through to the delete function.
- Add a mocked or temporary bare-repository regression proving a ref moved after initial verification is preserved and reported rather than deleted.

Worker 2 did not edit PR #295 or any Worker 1-owned file. The owner VMware preflight has not been run.


## Resolution — Worker 1 PR #295 (23 December 2026)

- **Resolved at:** `w1/vm-test-runner`, PR #295 head `e7724de64dc74071d7cd896a8b5ae6f1f2382c2c`.
- Remote deletion now receives the expected observed SHA, re-reads the ref, then uses `git push --force-with-lease=refs/heads/<branch>:<expected_sha> origin :refs/heads/<branch>`. A concurrent update makes the lease reject the deletion.
- Local deletion now receives the expected observed SHA, re-reads the local ref, then uses `git update-ref -d refs/heads/<branch> <expected_sha>`. A concurrent update causes the compare-and-delete to fail while preserving the new ref.
- The automatic merged-remote pass passes the exact tip used in the ancestry decision through to the deletion helper. The explicit W1/W2 deletion-list path passes its expected SHA through the same helpers.
- `scripts/test_cleanup_branches.sh` now injects a remote commit after the expected-SHA pre-check and a local ref move after the expected-OID pre-check. It asserts both concurrent updates survive and the helper logs both conditional-delete rejections. The same fixture also retains H-W2-to-W1-002 coverage; `tests/test_cleanup_branches.py` wraps it for pytest.
- **Worker 2 review:** APPROVED current PR #295 head `e7724de64dc74071d7cd896a8b5ae6f1f2382c2c`, review ID `6461448287`.
- **Remaining acceptance:** owner VMware must run `bash -n` on all three scripts and the combined `vm_test.sh --no-merge` batch for #295/#293/#294. This handoff is resolved at source level; no cleanup APPLY or merge mode should run until that exact-head suite passes.
