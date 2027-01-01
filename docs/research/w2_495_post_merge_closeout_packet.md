# W2 #495 — exact post-merge statistical-grid closeout packet

**Status:** review/validation closeout only; #495 remains OPEN and NOT ACCEPTED.  
**Prerequisite:** #514 acceptance. Do not begin #495 implementation or create a second W2 branch before then.  
**Artifact PR:** #502 (already merged).

## Immutable artifact identity

| Item | Verified value |
|---|---|
| PR #502 | Merged |
| Merge commit | `0bba8b8107db9040a72f430c6aa3b4093a09ef7d` |
| PR head in historical implementation record | `829927b93e2cf3df3dbc1fea608a1611ae632d17` |
| Simulation source blob | `8a0984d1ad0d9ce93ba7f0a61d944c1a94b17550` |
| Synthetic tests blob | `328012041a5604a495f18efc43ac17ea58d0fb64` |
| Full-grid JSON SHA-256 | `0207614e3a69dcba441f6485018db4f13a99144cba96ebf35a30eebcde96ccb7` |
| Default simulation seed | `49520261227` |
| Full design | 220 scenarios × 250 replications (55,000 replications) |
| Bootstrap draws | 2,000 primary; six paired 2,000-vs-10,000 sensitivities |

Mainline read-back confirmed the source and test blobs above. They are the immutable research artifact being audited; do not silently replace or regenerate the stored digest.

## Reproduction and hash-verification checklist after #514

- [ ] Confirm #514/#519 is accepted and merged; record its merge SHA and resulting main SHA before starting this audit.
- [ ] Fetch PR #502 source/test paths from main and require the exact blob SHAs above. If either differs, stop and explain the changed artifact; do not claim the old digest applies.
- [ ] Verify the note and full-grid report correspond to the same source, test, seed, DGP design and generated JSON digest.
- [ ] If a fresh numerical replay is required, run the declared command in an isolated environment:

```bash
python -m crypto_trader.false_alert_bound_stress --full-grid --replications 250 --bootstrap-draws 2000 --draw-sensitivity
```

Record stdout/stderr, exit code, source/test hashes, seed, scenario count, report SHA-256 and all six paired sensitivity rows. A replay is a new artifact; preserve the historical digest separately.
- [ ] Check 220 distinct scenarios, 250 replications each and 55,000 total replications. Check all five DGP families (homogeneous Poisson, Gamma/Lognormal-Poisson, negative-binomial weekly counts, burst/Markov and symbol/cohort shocks); 10/15/20/30/50/100 complete weeks; true-rate design points 0.05/0.08/0.10/0.12/0.20 per day; weekly Fano targets 1/1.5/2/4; cell-overlap modes; balanced/extreme weekly allocation.
- [ ] Check the six same-stream 2k/10k pairs (Poisson, Gamma-Poisson, negative binomial, burst/Markov, symbol cluster, extreme-week allocation). State explicitly that matching estimates show resampling Monte Carlo stability, not more independent weeks.
- [ ] Confirm unique physical `q_episode_id` union is the family-rate denominator; cell marginal sums are diagnostics only.
- [ ] Report Monte Carlo intervals and NOT_EVALUABLE/support-exclusion rates, not just pooled estimates.

## Required findings to preserve

- 52,885 / 55,000 replications were support-evaluable.
- Pooled descriptive EWT-1 coverage was 95.04%, but 37 / 220 scenario-specific Monte Carlo intervals had upper endpoints below 95%.
- In the adverse symbol/cohort clustering case (true rate 0.12/day, 20 weeks, 100 symbols, shared shock 0.75), coverage was 50.4% (44.2–56.5%) and false-pass probability was 48.8%.
- The adverse case is evidence against robust 95% control under that plausible clustered DGP; pooled coverage must not conceal it.
- The paired 2,000/10,000 comparisons produced identical reported operating metrics at the report precision. This only assesses resampling Monte Carlo stability.
- All 37 under-covered scenarios must remain visible. Do not remove/reweight them or tune the grid to improve pooled coverage.

## Closeout decision — frozen

- EWT/Fano upper remains **PROVISIONAL**.
- Arbitrary dependence and unsupported cohorts remain **NOT_EVALUABLE**.
- The false-alert budget remains **B = 0.1 unique physical Q episodes per complete eligible-cohort UTC day**; do not relax it.
- The simulation does not establish a universal minimum number of weeks or a distribution-free guarantee. No negative-binomial replacement is accepted without a separate predeclared finite-sample coverage study.
- No threshold selection, validation peeking, market-rate estimate, real-data calibration, model/feature change or promotion follows from this simulation.

## Validation limitation / false-green rejection

The PR #502 record must preserve the owner's later finding that its apparent final `ALL_BRANCHES=PASS` was a false green: repository Ruff reported 51 findings, and the chained runner skipped full mypy and full pytest before a later 19-test quote-pilot block returned zero. This did **not** validate the full repository. Earlier targeted source Ruff/mypy and `tests/test_false_alert_bound_stress.py` (36 tests) are separate historical evidence on the unchanged source/test blobs; they do not repair the failed full-run gate.

A future closeout must attach a proof-bearing owner report with independently captured stage exits and exact expected=actual SHA. Never accept a final shell status that can be overwritten by a later stage.

## Stop condition

This packet is not acceptance and does not close #495. It prepares a post-#514, post-merge review of the immutable #502 artifacts. #507/#510 and #484 remain downstream in the existing queue.
