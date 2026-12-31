# EXP-005 · The right delivery verdict at the wrong time

**Keep the baseline controller and the 500 Hz geometry check.** Both RGB methods found every fix and every loss in EXP-003 v1, including the known loss at S030. Neither method recovered the exact verification time of any delivery. At the primary 25 Hz setting, the clear overview agreed with geometry on all 160,800 held-out frames, yet it verified all 339 deliveries **24–26 ms early**. The block briefly left the accepted region between captures. At 50 Hz the cameras captured that exit, but both methods labeled it inside.

[Protocol](PROTOCOL.md) · [Input lock](freeze.json) · [Pair traces](assessment/pairs.jsonl.gz) · [All comparisons](assessment/metrics.json) · [Reproduction](REPRODUCE.md) · [Checksums](SHA256SUMS)

## Would a camera change the controller decision?

No, on this archive. EXP-003 compared the original pickup script with one moving the pickup target 1 mm to the right. A **fix** is a baseline miss followed by a candidate delivery on the same start; a **loss** is the reverse. The three groups have different selection rules and are not pooled. All pairs were valid. These counts apply to full geometry, every sampled geometry control and every RGB comparison.

| Starts | Baseline delivered | Candidate delivered | Both | Fixed | Lost | Neither |
|---|---:|---:|---:|---:|---:|---:|
| Known | 2/3 | 2/3 | 1 | 1 | 1 | 0 |
| Local perturbations | 18/30 | 20/30 | 11 | 9 | 7 | 3 |
| Held out in EXP-003 | 170/400 | 169/400 | 159 | 10 | 11 | 220 |

- **Known:** S030 lost, S071 both, S072 fixed. Equal totals conceal two changes.
- **Local:** losses L001–L007; fixes L017, L019 and L021–L027. These neighborhoods overrepresent the positive side of the pickup range.
- **Held out:** losses H116–H126, fixes H286–H295. The net change was −0.25 percentage points (42.50% to 42.25%), but 21/400 starts changed outcome. At H116 (−8.441 mm), the baseline verified at 5.266 s and the candidate never entered. At H286 (+8.591 mm) those outcomes reversed. The primary clear RGB time was 5.240 s for both successful episodes.

All six sampled controls and all 72 RGB settings had **zero episode false positives** (0/2, 0/22, 0/461 reference misses) and **zero false negatives** (0/4, 0/38, 0/339 deliveries), respectively. Agreement was 6/6, 60/60 and 800/800. This holds against full geometry and, for RGB, against each matching sampled control. No pair label changed; no fix or loss was invented or missed.

The original rule requires complete, verified groups, a fix somewhere and **no** delivery or motion losses anywhere. All compared motions finished at 6.118 s, even on misses. Substituting only the delivery judge, every setting still rejected replacement. S030 alone suffices. The separate 400-only diagnostic also rejected replacement because of the 11 losses; it is not the release rule.

## S030: two ways to miss an exit

The baseline first entered at tick 2107 (4.214 s), left at 2121 (4.242 s) and reentered at 2133 (4.266 s). The 24 ms outside interval reset the one-second clock. The first valid delivery was tick 2633 (5.266 s). The candidate never entered.

![S030 baseline crops with the geometry label and both RGB decisions at each tick](S030.png)

*Columns are selected instants, not one uniform grid. Rows show clear overview, clear rear-offset overhead and covered overview. Each pair of predictions is mask / learned; 1 = inside, 0 = outside, ? = unknown. At 2125 and 2130 geometry is outside while both clear views say inside.*

1. **Sampling error:** 25 Hz phase zero checks 2120 and 2140. Both are inside. Even perfect labels at those instants produce tick 2620 (5.240 s), 26 ms early. There was no wrong captured label to correct.
2. **Image error:** shifting the same camera by 20 ms puts a capture at 2130. Sampled geometry resets and verifies at 2650, but RGB counts from 2110 and verifies at 2610, **80 ms earlier than the sampled control**. At 50 Hz, phase zero catches 2130 and the other phase catches 2125. Both RGB paths still miss the reset.
3. **Missing evidence:** the gray patch hides the release. At 25 Hz phase zero the first readable positive afterward is 2200, so RGB verifies at 2700 (5.400 s), 134 ms late. The final verdict survives because the block stays inside long enough.

## Timing across all capture grids

Signed differences in milliseconds are estimate minus reference, only where both verified. Phase is the delay from tick zero. Each range applies separately to known (4 shared deliveries), local (38) and held-out (339), both views and both methods. Clear and shadows-off times coincide. The two rightmost columns separate the image contribution from sampling the geometry itself.

| Rate, phase | Sampled − full | Clear − full | Covered − full | Clear − sampled | Covered − sampled |
|---|---:|---:|---:|---:|---:|
| **25 Hz, 0 ms** | −26 to −24 | −26 to −24 | +134 to +136 | 0 | +160 |
| 25 Hz, 20 ms | +34 to +36 | −46 to −44 | +154 to +156 | −80 | +120 |
| 5 Hz, 0 ms | +134 to +136 | +134 to +136 | +134 to +136 | 0 | 0 |
| 5 Hz, 100 ms | +34 to +36 | +34 to +36 | +234 to +236 | 0 | +200 |
| 50 Hz, 0 ms | +14 to +16 | −46 to −44 | +134 to +136 | −60 | +120 |
| 50 Hz, 10 ms | +4 to +6 | −36 to −34 | +144 to +146 | −40 | +140 |

All successful episodes followed one of **two** geometric traces: enter at 2107, exit at 2121, return at 2132 or 2133 and stay. The corresponding full delivery ticks were 2632 and 2633 (known: 3 and 1; local: 15 and 23; held out: 108 and 231). Every miss stayed outside throughout. Thus the fast and slow judgments all had ample time to converge on the same verdict. No archived miss tested a short entry that failed dwell, and no delivery was close to the eight-second deadline.

## Frame errors and unreadable views

At 25 Hz phase zero there were **no explicit frame false positives or false negatives** in any stream. The denominators below include unknowns as disagreements, not explicit negatives. Each cell gives **unknown inside / unknown outside** against sampled geometry, per verifier. Sampled inside / outside counts were 380 / 826, 3,610 / 8,450 and 32,205 / 128,595, respectively.

| View and condition | Known (1,206) | Local (12,060) | Held out (160,800) | Held-out agreement |
|---|---:|---:|---:|---:|
| Overview, clear or shadows off | 0 / 0 | 0 / 0 | 0 / 0 | 160,800 |
| Overhead, clear or shadows off | 0 / 120 | 0 / 1,320 | 0 / 14,232 | 146,568 |
| Overview, covered | 16 / 44 | 152 / 448 | 1,356 / 6,644 | 152,800 |
| Overhead, covered | 16 / 144 | 152 / 1,448 | 1,356 / 19,506 | 139,938 |

Every miss and no delivery had at least one unreadable clear overhead capture on this grid. For example, H116 candidate had 60 unknowns out of 201. **Not observing a qualifying delivery does not prove that the block was observed outside.** Covering the bin made ten captures per episode unreadable on each view, overlapping some existing overhead unknowns.

At shifted 25 Hz and both 50 Hz phases, each uncovered stream made exactly one false inside call per delivery (4, 38 and 339 per group), during the brief exit. No other grid or covered stream had explicit false positives; none had explicit false negatives. Shadows off changed eight clear overhead negatives to unknowns across seven held-out episodes on the shared render grid, including H082 candidate at ticks 1750 and 2475. It changed no first time. The mask and learned model emitted identical traces for each matched view and condition. This is not independent corroboration: both use the same color and visibility cues.

## What was tested

This was a retrospective comparison, not a blind test. The EXP-003 outcomes were public. The 400 starts sampled one lateral offset per 0.1 mm stratum across [−20, +20) mm. They were held out for that experiment, not a new independent draw here. The [development split, fits and thresholds](development/REPORT.md) came from EXP-001 and were locked before formal RGB scoring. No refitting, new starts, exclusions, controller calls or physics steps were used.

- **Reference:** restore 4,001 saved states per compared episode and run forward computations only. At 500 Hz all eight corners must be inside the bin with a 0.1 mm allowance for 500 elapsed ticks through 8 s inclusive. Latch the first verification; a miss has no time. For each camera grid, also score the exact flags at its captures. Require 501 consecutive full checks or 6, 26 or 51 captures at 5, 25 or 50 Hz. Outside or unknown resets the streak. Missing captures invalidate the comparison. No interpolation or extrapolation.
- **RGB:** original overview and rear-offset overhead independently, 640 × 480, original lights. Test clear, shadows disabled only, and an opaque gray patch at x `[240,425)`, y `[165,315)` during `[4.0,4.4)` s only. The patch changes images, not physics. The frozen mask compares orange bounds with the blue bin and a view-specific edge gap. Separate logistic models use 320 orange occupancy features. Both abstain below 20 orange or 500 blue pixels. Neither receives depth, state, time, ID, motion or the other camera.
- **Integrity:** the read-only EXP-003 audit matched its published result, including trace and command checks, motion, contacts, events and three known replays (integrity only). Both compared arms matched archived geometry, poses, TCP and dwell across 3,464,866 states. The six grids share 801 instants per episode; 2,774,664 clear and shadows-off renders underlie the completed pairs. Every shadow toggle changed pixels. Export rechecked the archive, pair identities, checksums, flags, first times and both predictions on all 82,946 retained transition crops. The [compact verifier](results.py) independently recomputes 79 results from the traces, not from fresh renders.
- **Storage stop:** after H386, 419 published shards occupied 2,696,846,799 bytes. The frozen runner stopped before publishing H387 at its 2,700,000,000-byte limit. After it exited, with 19 GiB free, [a separate resume script](resume_tail.py) raised only the shard ceiling to 3,000,000,000 bytes. It took the same lock, repeated the input and archive audit, validated the prefix and used the frozen renderer and scoring functions for H387–H400. H387's unpublished work was repeated. All 419 prior file hashes matched afterward. The final [433 shards](assessment/shards.json) total 2,791,625,848 bytes. No frozen file or completed case changed. Wall time included laptop sleep and is not a performance measurement.

## Limits on the conclusion

The [training-only challenge](development/challenge.json) already showed why these verdicts cannot establish general reliability. Across 70 additional training starts neither opening produced an entry ending outside. In artificial stills, moving the block from x = 48.0 to 48.2 mm across a side boundary did not change either overhead decision: the mask accepted both, the learned model rejected both. In a constructed 960 ms center visit surrounded by elevated poses, both learned models falsely verified delivery. These are counterexamples, not formal cases or estimates of error frequency.

A fixed simulated workcell, two similar success traces, one lighting toggle and a scheduled cover do not establish performance under different dynamics, colors, cameras or hardware. A projection can hide a failed corner check. The evidence supports recovering **this archived decision**, not certifying continuous containment from RGB, replacing the geometry judge or preferring the learned method. A stronger test would need new, independently locked cases with short entries, exits near the dwell threshold and deliveries close to the deadline.
