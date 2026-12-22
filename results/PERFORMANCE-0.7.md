# Performance review for ModKit 0.7

## Main result

The longer paired sandbox run measured a mean frame interval of 2.490 ms for West and 2.693 ms for Israel 0.20.1. The relative change was +8.18%. Visible draw count increased by 193. The GPU timing difference was more consistent than total frame time across launches. The mod and full game installation were left unchanged.

[Round measurements and settings](performance-0.7.json) include the second shorter comparison with a much larger frame-time difference. It is important to retain that result. The host can vary substantially between runs. This test cannot predict a particular player's FPS.

## Paired single-player sandbox

The complete Defilade 0.1.261 with DefiladeSE 1.1.3 ran under Godot 4.7.1, Forward+, Vulkan, RTX 4080 SUPER. The isolated host loaded the same bridge and fixture on each side. West was the original roster without Israel installed. The second configuration added only a staged copy of Israel. The engine reported a 3440 × 1440 viewport with the same internal scale in each pair. The camera, desert seed 451206, mode, graphic preset, placement list, factions and sample settings matched. Both configurations hid UI layers. The bridge detected no online session.

The formation contained 32 infantry, two Leopards, a Bradley, two Strykers, a Gepard, an APC and an excavator. West had zero Israeli model markers. For every sampled start and end on the candidate side the inspection found 32 Israeli infantry nodes and eight vehicle replacements or additions, including two Merkavas, one Namer IFV, two Eitans, one Machbet, one M113 and one D9. The bridge recorded positions and kinds. It did not lock every animation pose or incidental effect.

For the active runs, the game simulation clock advanced in every measured round. The fixture pinned unit placements each frame. This creates a comparable rendering and update workload with no enemies firing or pathfinding orders. The fixture itself adds the same bookkeeping to both sides. A full battle, destructible structures, building-heavy loads, networked play and voice activity need separate trials.

| Pair and order | Rounds × frames per side | Mean interval West / Israel, ms | Change | GPU West / Israel, ms |
| --- | ---: | ---: | ---: | ---: |
| 0.6 fixed, Israel first | 5 × 360 | 2.104 / 2.269 | +7.83% | 1.894 / 2.107 |
| 0.6 active, West first | 5 × 500 | 2.382 / 2.631 | +10.44% | 1.924 / 2.176 |
| 0.7 active, Israel first | 5 × 500 | 2.271 / 3.323 | +46.34% | 1.934 / 2.164 |
| 0.7 longer active, West first | 8 × 800 | 2.490 / 2.693 | +8.18% | 1.947 / 2.172 |

Total measured frame intervals across the four paired runs were 26,400. Each shorter round discarded 120 warm-up frames, the long run discarded 200. Separate launches minimize shared resources across sides but introduce clock, shader cache and background load differences. The short 0.7 Israel rounds varied from 2.639 to 4.134 ms while GPU times stayed close to the other runs. There is no direct script self-time trace to attribute that difference. Re-run under controlled background load before assigning it to the mod.

### Long run

| Metric | West | Israel | Change |
| --- | ---: | ---: | ---: |
| Throughput, forced frames per second | 401.70 | 371.30 | −7.57% |
| P95 interval, ms | 4.229 | 4.006 | −5.26% |
| P99 interval, ms | 4.966 | 4.968 | +0.04% |
| Viewport GPU, ms | 1.947 | 2.172 | +11.56% |
| Visible draws | 555 | 748 | +34.77% |
| Visible primitives | 1,711,200 | 2,162,128 | +26.35% |
| All draws | 1,432 | 1,822 | +27.23% |
| Texture memory, MiB | 5,383.0 | 5,971.2 | +588.3 MiB |
| Host node count | 14,265 | 14,583 | +318 |

The video memory monitor increased by about 643 MiB. Texture memory belongs to the same process, so these numbers must not be added together. The wall-clock sample measures requested frames without display presentation. Medians of the round means, nearest-rank percentiles and counters are computed independently. Individual FPS changes on display depend on frame caps and other game work. The P95 difference is within a noisy series.

To reproduce, use the [session instructions](../docs/LIVE.md) with [sandbox-live.gd](../examples/sandbox-live.gd), 8 rounds, 800 frames and 200 warm-up frames. For the paused run use [sandbox.gd](../examples/sandbox.gd). Use fresh names and confirm mod markers and the simulation clock in the reports. The SDK selection probe returned no usable selection field in this sandbox. See also [the paused report](LIVE-0.6.md).

## Static prop experiments

These are separate model viewport trials. The mod's D9 was frozen and used as a known complex prop. An actual digger needs moving parts. Do not deploy these candidates on vehicles. A Blender batch reduced four named mesh nodes and preserved five small parts. The three levels contained 14,028, 8,643 and 4,606 triangles. Running generation again used two validated cached results without launching Blender.

Each pair compared ordinary duplicates and the optimized form with matching transforms, lights and review camera, five rounds of 200 frames per variant. The first four tests ran inside a host with a running sandbox. The last two used a fresh startup host with a dedicated model viewport. Compare only within each pair. Images were sampled on a two-pixel grid at a 0.04 channel threshold.

| Copies | Grid and tiers | Visible draws | Primitives after | GPU time before / after, ms | Changed samples |
| ---: | --- | ---: | ---: | ---: | ---: |
| 36 | Four cells, original | 27 → 36 | 505,008 | 0.199 / 0.201 | 0.000% |
| 36 | Four cells, near and medium | 27 → 36 | 408,078 | 0.199 / 0.188 | 0.896% |
| 144 | Four cells, original | 27 → 36 | 2,020,032 | 0.467 / 0.448 | 0.001% |
| 144 | Four cells, medium and far | 27 → 36 | 953,928 | 0.467 / 0.295 | 2.765% |
| 144 | One centered cell, original | 27 → 9 | 2,020,032 | 0.465 / 0.448 | 0.000% |
| 144 | One centered cell, far | 27 → 9 | 663,264 | 0.465 / 0.232 | 3.648% |

The renderer already submitted only 27 visible draws for the ordinary copies. Four-cell grouping increased the number of draws. The tool now warns about that outcome. With a centered 120-unit cell and all placements visible, the full-detail variant cut the visible draws by two thirds, with a much smaller 3.66% GPU time reduction. Selecting the far tier for all instances saved 50.11% of model viewport GPU time and changed 3.65% of sampled pixels. This is a deliberately aggressive upper-end test. Large cells can hurt occlusion and distance transitions in a corridor.

For a real scene, start with rigid clutter, group by level and room, test partial visibility and compare close views. Measure the main mod by separating infantry-only and vehicle-only workloads before changing its assets. Check material passes, hidden originals and texture residency first.

## Additional checks

A staged Merkava import exposed 201 bones, one clip and 64,752 triangles. Runtime validation sampled nine poses. This check covers model import and animation sampling.

Before and after the review, the same 104 release files had identical relative paths, modification times and SHA-256 digests. The toolkit packages contain code, original fixtures and aggregate results. Game data, mod files, captures and raw logs stay outside the distributions.
