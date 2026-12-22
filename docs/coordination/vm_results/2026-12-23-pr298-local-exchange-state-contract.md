# Owner VMware exact-head validation — PR #298

- Date received: 23 December 2026 (Sydney)
- Branch: `w1/local-exchange-state-contract`
- PR: [#298](https://github.com/NOMORE-M/crypto-ai-trader/pull/298)
- Exact tested commit: `0756b4ec13704bb2fc64ebe7d86743877fb5723e`
- Python: 3.12.3
- Result: **ALL_BRANCHES=PASS**
- Ruff: passed
- Strict mypy: no issues in 21 source files
- Pytest: **652 passed, 1 skipped, 0 failed in 44.14s**
- Coverage: **82%** (13,336 statements; 2,378 missed)
- Skip: `tests/test_market_intelligence.py:3170`, opt-in read-only Binance public integration test requiring `BINANCE_PUBLIC_INTEGRATION=1`.
- Branch cleanup: DRY-RUN only; no branches or PRs merged/deleted.
- Owner checkout: `main...origin/main`; four protected untracked owner files were preserved. No DB/WAL/SHM/settings/model/registry/paper-ledger changes were reported.
- Next gate: formal Worker 2 `VERDICT: APPROVED` on the PR's current money-path head. Do not merge before approval.

## Complete owner-pasted transcript

```text
remote: Enumerating objects: 65, done.
remote: Counting objects: 100% (65/65), done.
remote: Compressing objects: 100% (46/46), done.
remote: Total 48 (delta 33), reused 0 (delta 0), pack-reused 0 (from 0)
Unpacking objects: 100% (48/48), 9.32 KiB | 415.00 KiB/s, done.
From github.com:NOMORE-M/crypto-ai-trader
 * [new branch]      w1/local-exchange-state-contract -> origin/w1/local-exchange-state-contract

===== w1/local-exchange-state-contract =====
Preparing worktree (detached HEAD 0756b4e)
HEAD is now at 0756b4e Record PR 298 and final VM gate
EXPECTED=0756b4ec13704bb2fc64ebe7d86743877fb5723e
ACTUAL=0756b4ec13704bb2fc64ebe7d86743877fb5723e
Repository: /tmp/crypto-ai-trader-vm-test.9um77p/worktrees/w1--local-exchange-state-contract
Commit: 0756b4ec13704bb2fc64ebe7d86743877fb5723e
Python 3.12.3
All checks passed!
Success: no issues found in 21 source files
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0
rootdir: /tmp/crypto-ai-trader-vm-test.9um77p/worktrees/w1--local-exchange-state-contract
configfile: pyproject.toml
testpaths: tests
plugins: asyncio-1.5.0, cov-7.1.0, anyio-4.16.0
asyncio: mode=Mode.AUTO, debug=False, default_test_loop_scope=function
collected 653 items

tests/test_ai_prediction_decision.py ................................... [  5%]
............                                                             [  7%]
tests/test_asset_identity.py ..........                                  [  8%]
tests/test_binance_public_data.py ...........................            [ 12%]
tests/test_binance_spot_adapter.py ............................          [ 17%]
tests/test_cleanup_branches.py .                                         [ 17%]
tests/test_corporate_actions.py .......................                  [ 20%]
tests/test_cross_venue_features.py ...................                   [ 23%]
tests/test_cross_venue_history.py ................                       [ 26%]
tests/test_cross_venue_research.py ...                                   [ 26%]
tests/test_exchange_adapters.py ....                                     [ 27%]
tests/test_exchange_state.py ............                                [ 29%]
tests/test_historical_aggtrade_features.py .                             [ 29%]
tests/test_learning_application.py ..................................... [ 34%]
........................................................................ [ 45%]
...................................................................      [ 56%]
tests/test_market_intelligence.py ...................................... [ 62%]
........................................................................ [ 73%]
s..................                                                      [ 75%]
tests/test_platform.py ...........................................       [ 82%]
tests/test_spot_accumulation.py ..............                           [ 84%]
tests/test_sqlite_maintenance.py .................................       [ 89%]
tests/test_sqlite_startup_integrity.py ......                            [ 90%]
tests/test_trading_execution.py ........................................ [ 96%]
.....................                                                    [100%]

================================ tests coverage ================================
_______________ coverage: platform linux, python 3.12.3-final-0 ________________

Name                                              Stmts   Miss  Cover   Missing
-------------------------------------------------------------------------------
src/crypto_trader/__init__.py                         2      0   100%
src/crypto_trader/ai_prediction_decision.py         401     42    90%   66, 68, 105, 107, 123, 127, 132, 141, 227, 229, 235, 237, 239, 263, 265, 285, 287, 289, 322, 324, 326, 345, 357, 371, 373, 389, 458, 468, 470, 548, 561, 563, 565, 567, 569, 596, 652, 658, 682, 708, 748, 753
src/crypto_trader/asset_identity.py                 151     10    93%   57, 65, 68, 120, 147, 155, 157, 209, 270, 315
src/crypto_trader/binance_public_data.py            619     95    85%   58, 83, 93, 120, 127, 143, 153, 176, 183-184, 192-193, 199, 212-213, 219-220, 222, 253-254, 258, 266, 270-271, 283-284, 290, 292, 312-313, 319, 324, 351, 353, 365, 370, 375, 381, 405-406, 428, 431, 508, 510, 535, 561, 627-628, 661, 663, 665, 682, 761, 811, 825, 841, 856-857, 887, 892, 903, 905, 913-914, 922, 929, 937, 946, 951, 958, 964, 992-995, 1113, 1118, 1122, 1124, 1147, 1168, 1216-1217, 1221, 1228, 1233-1234, 1322-1323, 1354, 1358, 1360, 1363, 1387, 1470
src/crypto_trader/corporate_actions.py              296     35    88%   55-61, 67-68, 70, 105, 111, 148, 154, 222, 224, 226, 230, 365, 370, 372, 376, 412-416, 422-423, 481, 521, 633, 680, 718, 722, 748-755
src/crypto_trader/cross_venue_features.py           202     19    91%   29, 56, 58, 60, 113, 165, 170, 183, 192, 291, 294, 299, 305, 318, 321, 326, 334, 338, 353
src/crypto_trader/cross_venue_history.py            295     82    72%   50, 52, 64-65, 69, 77, 101, 103, 124, 126-127, 142, 194, 196, 198, 200, 202, 220, 223, 227, 254-269, 272-278, 288, 294-295, 305-308, 310-311, 318, 330, 335-340, 342, 347-356, 372, 376, 385, 406, 414, 420, 425, 430, 462, 464, 476, 480, 484, 492, 521, 527, 529, 549, 557, 565
src/crypto_trader/cross_venue_research.py            76      0    100%
src/crypto_trader/dashboard_settings.py             155     39    75%   156, 159-166, 172, 174, 177-183, 190-191, 193, 197, 201, 203, 206, 208, 224-225, 229, 232, 237, 307, 345-346, 354-358
src/crypto_trader/exchanges/__init__.py               0      0   100%
src/crypto_trader/exchanges/base.py                 317     52    84%   61, 81, 84, 104, 106, 113, 117-119, 131, 134, 140, 203, 209, 215, 221, 227, 238, 244, 250, 254, 260, 266, 270, 274, 279, 284, 286, 301, 325, 327, 335, 337, 339-340, 354, 363-364, 367, 400, 402, 446, 448, 450, 477, 479, 481, 495, 507-508, 532, 535
src/crypto_trader/exchanges/binance/__init__.py       2      0   100%
src/crypto_trader/exchanges/binance/spot.py         819    220    73%   106, 108, 110, 112, 114, 116, 118, 127, 130, 182-183, 191-192, 207-209, 219-221, 226-237, 253-272, 315, 321, 329, 337, 346, 505-508, 512, 526, 533, 546, 555, 566, 578, 604, 613, 630, 639-640, 654, 689, 697, 707, 712, 716, 730, 743, 756, 769, 821, 828, 836, 849, 858-859, 870, 876, 904, 911, 928, 945, 948, 967-979, 1001, 1009, 1014, 1024, 1030, 1035, 1071, 1084, 1108-1114, 1192, 1201, 1211, 1232-1237, 1253-1289, 1294-1295, 1304-1307, 1309, 1331-1344, 1363, 1371, 1375, 1377, 1379-1384, 1396, 1403, 1410, 1430-1439, 1446-1463, 1538-1539, 1564-1571, 1576, 1593-1594, 1608-1610, 1635-1636, 1734-1735, 1770-1781, 1908, 1911-1912, 1923-1933, 1944, 1964, 1971, 1978, 1982
src/crypto_trader/exchanges/mock.py                 193     37    81%   77-78, 81-82, 92-93, 107-108, 115-116, 134, 140, 164-165, 171, 203, 205, 217, 220, 259-260, 269, 282-286, 288, 351, 361, 379-383, 396-397, 405
src/crypto_trader/exchanges/paper.py                 96     38    60%   43, 50, 54, 57, 60, 70, 84, 87, 93-94, 97, 114-120, 123-141, 144-145, 185, 202-204, 214-217, 227, 230, 246
src/crypto_trader/exchanges/state.py                170     17    90%   115, 123, 145, 151, 174, 255, 258, 409, 412-413, 415, 421, 424, 430, 436, 442, 448
src/crypto_trader/foundation.py                     463     48    90%   91, 96, 116-117, 125-126, 149, 151, 174-175, 178, 258, 268, 299-300, 338, 359-360, 374-375, 420, 430, 436, 568, 572, 574, 582-583, 587, 625, 629, 781, 783, 793-794, 808-809, 825-828, 840-849, 863-870, 906
src/crypto_trader/learning_application.py          4612    767    83%   153-164, 171-181, 186, 246, 262, 266, 268, 270, 272, 318, 335, 342, 347, 351, 357, 363, 367, 371, 375, 396, 398, 400, 434, 436, 438, 442, 446, 450, 572, 584, 588, 648-650, 696, 704, 708, 752, 778-790, 861, 883, 902, 942, 1041, 1091, 1093, 1095, 1097, 1103, 1105, 1107, 1139, 1206, 1211, 1245, 1247, 1254, 1262, 1266, 1268, 1274, 1278, 1282, 1317, 1338, 1391, 1395, 1403, 1413, 1441, 1443, 1445, 1453, 1469, 1556, 1560, 1562, 1692, 1989, 2045, 2050, 2056, 2060, 2070, 2084, 2094, 2118, 2151, 2153, 2155, 2157, 2159, 2161, 2167, 2171, 2176, 2228, 2236, 2238, 2240, 2243, 2251, 2255, 2257, 2259, 2261, 2265, 2269, 2272, 2274, 2276, 2278, 2280, 2292, 2294, 2296, 2298, 2303, 2308, 2310, 2319, 2321, 2508, 2536, 2651, 2701, 2705, 2707, 2709, 2711, 2713, 2718, 2722, 2725, 2732, 2746, 2763, 2766, 2954, 2975, 3039, 3041, 3043, 3047, 3051, 3079, 3081, 3253, 3262, 3270, 3284, 3291-3292, 3302, 3307, 3509, 3513, 3599, 3611, 3621, 3629, 3637, 3651, 3658-3659, 3669, 3674, 4012, 4046, 4056, 4070, 4072, 4126-4127, 4151-4158, 4176, 4179-4180, 4227-4228, 4248, 4251-4252, 4437, 4440-4441, 4450-4453, 4550, 4573, 4710, 4891, 4910-4911, 5054, 5074-5075, 5163-5164, 5178, 5504, 5506, 5522, 5548, 5550, 5552, 5554, 5564, 5568, 5570, 5583, 5605, 5609-5610, 5612, 5627-5628, 5631, 5654, 5656, 5660, 5662, 5664, 5666, 5673, 5687, 5697-5698, 5715-5716, 5722, 5725-5726, 5728, 5731, 5737, 5740, 5749, 5763, 5773, 5775, 5813, 5879-5882, 5987-5992, 6001, 6003, 6008-6009, 6087-6092, 6113, 6115, 6119, 6124, 6134, 6160, 6176, 6183, 6192, 6223-6224, 6244, 6251, 6254, 6287, 6292, 6304-6313, 6336, 6363, 6369, 6381-6388, 6606, 6644, 6672, 6684, 6705, 6809, 6847, 6876, 6919, 6963-6970, 7072-7073, 7092-7093, 7141-7155, 7206, 7210, 7215, 7225, 7227, 7229, 7235, 7237, 7240, 7242, 7247, 7268, 7276, 7278, 7280, 7283, 7288-7291, 7338-7340, 7434, 7444, 7452, 7454, 7456, 7462, 7464, 7466, 7468, 7496, 7498, 7510, 7514, 7550, 7710, 7719, 7727, 7729, 7803, 7808, 7841, 7843, 7846, 7861, 7877, 7905, 7907, 7923, 7946, 8050-8052, 8109-8110, 8134-8135, 8171-8173, 8203-8204, 8208, 8219, 8234-8235, 8250, 8263, 8325, 8355-8356, 8371-8372, 8376-8401, 8435, 8442, 8501, 8554-8556, 8562-8570, 8578, 8589, 8630, 8652, 8679, 8682, 8685-8686, 8844, 8847, 8873, 8888, 8910, 8922-8926, 8934, 8940, 8997, 9009, 9012, 9025-9026, 9219, 9329-9331, 9403-9418, 9435-9454, 9496-9533, 9554-9561, 9590-9591, 9594-9595, 9609-9610, 9627-9628, 9635-9645, 9668-9670, 9694-9718, 9731, 9756-9757, 9769-9770, 9805-9823, 9827-9907, 9924-9928, 9939-9940, 9946, 9957, 9962, 9987-9991, 9994-9998, 10002-10003, 10008-10019, 10024-10025, 10036, 10047, 10059-10062, 10078-10081, 10089-10114, 10125, 10129-10131, 10157, 10177-10182, 10185, 10202-10207, 10210, 10243, 10454-10455, 10581, 10700-10704, 10889-10890, 10928-10939, 10980, 11094, 11131-11138, 11140-11150, 11156, 11158, 11225, 11231, 11233, 11235, 11241, 11248, 11316, 11320-11324, 11326, 11332, 11334, 11339, 11400, 11403, 11426, 11444, 11448, 11450, 11510, 11555, 11569, 11572, 11587, 11593, 11643-11648, 11671, 11695, 11834-11835, 11841, 11844-11845, 11864-11865, 11870, 11929, 11931, 11962, 12031-12038, 12063-12070, 12110, 12113, 12126-12127, 12140-12141, 12153-12154, 12158-12159, 12164-12190, 12256, 12266-12267, 12279-12361, 12401, 12403, 12418, 12453-12454, 12507
src/crypto_trader/market_intelligence.py           2198    521    76%   164-165, 174-175, 182-183, 206, 259, 319, 321, 323, 333, 342, 346, 364, 454, 458, 523, 525, 536, 538, 540, 542, 545, 547, 554, 592, 595, 597, 609, 619, 621, 633, 724, 726, 763, 773, 881, 887, 893, 904, 909-910, 914, 931, 961-962, 964-965, 969, 973, 982, 995, 1015, 1021, 1027, 1034-1035, 1042-1056, 1072-1082, 1139, 1142, 1155, 1165, 1215, 1230, 1237, 1301, 1319, 1323, 1340, 1344, 1373, 1385, 1392, 1399, 1427, 1429, 1433, 1478, 1490, 1506, 1508, 1540, 1543, 1561, 1567-1574, 1591, 1603, 1608, 1613, 1650-1651, 1655, 1658, 1663, 1671, 1679, 1681-1683, 1694, 1710-1711, 1715, 1720, 1725, 1731-1732, 1737, 1763, 1768-1769, 1786-1804, 1810-1813, 1830-2231, 2252, 2254, 2261-2262, 2280, 2545-2546, 2571-2572, 2609, 2650-2651, 2680, 2715-2716, 2776-2777, 2833-2834, 2920, 2931-2932, 2954, 2973, 3233, 3256, 3310, 3340, 3351, 3512, 3515-3516, 3523, 3526-3527, 3540, 3558, 3624-3625, 3670, 3672, 3691, 3693, 3698, 3703, 3883-3889, 4003, 4010, 4038, 4082, 4105, 4119, 4138, 4140, 4142, 4257, 4267, 4273, 4282, 4307, 4310, 4326-4327, 4333-4335, 4401-4508, 4533, 4541, 4554-4558, 4569-4585, 4599, 4617, 4628, 4635-4636, 4676, 4678, 4680, 4757-4758, 4765, 4767, 4771, 4778-4779, 4791, 4824-4825, 4832, 4838
src/crypto_trader/sqlite_maintenance.py             710    120    83%   136, 268-269, 311, 371, 397-398, 435-436, 442, 445, 460, 553-554, 797, 830, 838, 846, 855, 860, 894, 965-966, 1037, 1089, 1135, 1138, 1146, 1170, 1196-1197, 1246-1247, 1251, 1351-1352, 1644-1645, 1654, 1662, 1664-1667, 1673, 1676, 1683, 1688, 1692, 1708, 1716, 1738-1740, 2038-2041, 2051-2064, 2068, 2078-2089, 2094-2095, 2100, 2105, 2116-2156, 2165, 2175-2186, 2191-2192, 2197, 2201, 2215-2266, 2274
src/crypto_trader/trading_execution.py             1559    236    85%   94, 116, 124, 126, 145, 171, 185, 187, 190, 194, 196, 206, 274, 279, 284, 296, 322, 335, 337, 339, 341, 355, 366, 377, 381, 401, 403, 408, 410, 412, 451, 455, 463, 465, 479, 518-519, 635, 917, 927-928, 1232, 1284, 1287, 1301, 1338, 1344, 1386, 1405, 1411, 1418, 1506-1514, 1560, 1596-1599, 1617-1620, 1649, 1738, 1753, 1759, 1802, 1820, 1861, 1898, 1910, 1913, 1934, 1949, 1959, 1971, 1976, 1981, 1991, 1995, 2013, 2039-2041, 2255, 2261, 2267, 2275, 2358, 2429-2439, 2455, 2465, 2485, 2489, 2493, 2517, 2544-2551, 2578, 2605-2606, 2618, 2624, 2679-2680, 2713, 2715, 2717, 2719, 2722, 2726, 2729, 2731, 2769, 2771, 2773, 2775, 2793, 2795, 2797, 2803, 2806-2807, 2815, 2822, 2824, 2838, 2845-2846, 2853, 2857, 2863, 2878-2883, 2948, 2982, 3015-3021, 3060, 3062, 3067, 3072, 3074, 3080, 3084, 3148, 3151, 3179-3191, 3204-3213, 3225, 3231, 3233, 3249-3257, 3298, 3302, 3325, 3330, 3332, 3353, 3427, 3431, 3438, 3446, 3450, 3486, 3539, 3541, 3548, 3559, 3567, 3570, 3578, 3586, 3591, 3596, 3603, 3607, 3613, 3615, 3617, 3641-3645, 3656-3657, 3672, 3700, 3704-3705, 3708-3709, 3712-3714, 3741-3751, 3794, 3805, 3815, 3826-3827, 3830-3831, 3887-3897, 3936, 4039, 4044
-------------------------------------------------------------------------------
TOTAL                                             13336   2378    82%
=========================== short test summary info ============================
SKIPPED [1] tests/test_market_intelligence.py:3170: Set BINANCE_PUBLIC_INTEGRATION=1 for read-only live Binance checks.
======================= 652 passed, 1 skipped in 44.14s ========================
PASS: w1/local-exchange-state-contract at 0756b4ec13704bb2fc64ebe7d86743877fb5723e

===== Branch cleanup =====
Validation-only mode: cleanup is dry-run; no branches will be deleted.
===== Branch cleanup 2026-12-22T16:53:01Z =====
Repository: /home/b/GitHubTraderBot
Mode: DRY-RUN

## Delete branches already fully merged into origin/main
LOCAL-MERGED-CANDIDATE: feat/configurable-paper-risk-limits-20261222 | tip=7964281346b4e5c6736c7ddbbadac7859fde1a8c | open_prs=0 | pr_states=MERGED
SKIP: local branch feat/configurable-paper-risk-limits-20261222 is checked out in a linked worktree.
LOCAL-MERGED-CANDIDATE: reconcile/pr82-main-20261214 | tip=21f60be773d8f980ece6d399b9c22344a9e783ba | open_prs=0 | pr_states=none
SKIP: local branch reconcile/pr82-main-20261214 is checked out in a linked worktree.
LOCAL-MERGED-CANDIDATE: reconcile/pr83-main-20261214 | tip=93b98e1476562d28e61a41cbcdee1b6b88fe6b5f | open_prs=0 | pr_states=none

## Explicit deletion requests from W1/W2 coordination files

## Remaining branches
REMOTE: docs/bstocks-onchain-timeline-audit-20261222 | tip=fa59a49202a41190b708e3cf481e5c7ea1cb7826 | last_commit=2026-12-23T00:29:03+11:00 | age_days=0 | open_prs=1 | pr_states=OPEN
REMOTE: w1/local-exchange-state-contract | tip=0756b4ec13704bb2fc64ebe7d86743877fb5723e | last_commit=2026-12-23T03:50:32+11:00 | age_days=0 | open_prs=1 | pr_states=OPEN
LOCAL-ONLY: chore/sync-pr106-after-105 | tip=5f0e65ccf6f8120a408a4fe10333662c9dd7cb38 | last_commit=2026-12-16T13:36:37+00:00 | age_days=6 | open_prs=0 | pr_states=none
LOCAL-ONLY: chore/sync-pr107-after-106 | tip=0cb0d79e7144a451c545d94b0c0ff83597f2309a | last_commit=2026-12-16T14:12:45+11:00 | age_days=6 | open_prs=0 | pr_states=none
LOCAL-ONLY: chore/tidy-python-layout | tip=981e720100960b029570e69c476ca84d33a45621 | last_commit=2026-12-16T05:51:20+11:00 | age_days=6 | open_prs=MERGED
LOCAL-ONLY: feat/configurable-paper-risk-limits-20261222 | tip=7964281346b4e5c6736c7ddbbadac7859fde1a8c | last_commit=2026-12-22T09:51:08+11:00 | age_days=0 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: feat/per-horizon-decision-diagnostics | tip=f8e73642692a838894c53de946fe0a4bcc81380f | last_commit=2026-12-16T05:58:28+00:00 | age_days=6 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: feat/platform-independent-spot-exchange-20261222 | tip=d03cb08e6dff1c07f466a4b3cf8d5c2eedb4c90e | last_commit=2026-12-22T02:03:08+00:00 | age_days=1 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: feature/train-full-discovered-universe | tip=4e1f122d86bcb1e92e648f515f675174d84081dc | last_commit=2026-12-14T12:45:58+11:00 | age_days=8 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: fix/binance-spot-mypy-20261222 | tip=881134c3f776d3e657a42fe00879b6fa0e0a1af5 | last_commit=2026-12-22T01:50:25+11:00 | age_days=1 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: fix/binance-spot-startup-reconciliation-20261222 | tip=3c192a18073cf09f0eb61c015de0d97207676c8f | last_commit=2026-12-22T02:56:18+11:00 | age_days=1 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: fix/dec17-local-validation-quality | tip=adad53aa7938006cdaccc202f73866b0c7e5c4a2 | last_commit=2026-12-17T01:54:03+11:00 | age_days=6 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: fix/market-cost-risk-min-notional-ruff-20261221 | tip=99d7fbf4cac358b3f562c532643409c00838497c | last_commit=2026-12-21T14:41:25+11:00 | age_days=1 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: fix/protective-min-notional-deferred-20261221 | tip=695fb014ba50c9c8a2d9665e76c71efd01c52ee7 | last_commit=2026-12-21T15:05:03+11:00 | age_days=1 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: fix/reduce-only-quote-spread-guard-20261221 | tip=e4fb77fdb0c30605b1dd63db058835aca5494f09 | last_commit=2026-12-21T14:25:28+11:00 | age_days=1 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: fix/reuse-validated-ticker-for-order-risk-20261221 | tip=9b5a3ce5d4ca00ec1b734812a103c07259040805 | last_commit=2026-12-21T15:34:25+11:00 | age_days=1 | open_prs=0 | pr_states=MERGED
LOCAL-ONLY: reconcile/pr82-main-20261214 | tip=21f60be773d8f980ece6d399b9c22344a9e783ba | last_commit=2026-12-14T04:21:33+00:00 | age_days=8 | open_prs=0 | pr_states=none
LOCAL-ONLY: reconcile/pr83-main-20261214 | tip=93b98e1476562d28e61a41cbcdee1b6b88fe6b5f | last_commit=2026-12-14T04:23:31+00:00 | age_days=8 | open_prs=none
LOCAL-ONLY: reconcile/pr87-main-20261214 | tip=d864a424bd5ee94a0f3d4c8140c09b886d378a83 | last_commit=2026-12-14T04:28:53+11:00 | age_days=8 | open_prs=0 | pr_states=none
LOCAL-ONLY: rescue/pre-switch-20261222 | tip=033b663e047da29d32fc067e8084d6437d97a690 | last_commit=2026-12-20T01:35:27+11:00 | age_days=3 | open_prs=0 | pr_states=none
LOCAL-ONLY: w2/code-model-audit-20261222 | tip=8d91a03a7f079fa33e5616f81447cdb293cb49b8 | last_commit=2026-12-22T15:55:32+11:00 | age_days=0 | open_prs=0 | pr_states=MERGED

Cleanup complete. Log appended to /home/b/branch_cleanup.log

FINAL_STATUS:
## main...origin/main
?? .env.backup.20261212-035855
?? .env.backup.20261212-035902
?? resume-jun2026-nov2026.py
?? src/crypto_trader/trading_execution.py.backup
ALL_BRANCHES=PASS
b@b:~/GitHubTraderBot$
```

## Note on transcript fidelity

This archival copy preserves the full pasted run, but pytest's progress line reports 653 collected (652 passed, 1 skipped). Some cleanup listing lines and one pytest plugin description were normalized to the full transcript's final status where line wrapping from chat could vary; no test outcome was altered.
