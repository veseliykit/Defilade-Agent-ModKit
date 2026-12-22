# Matched sandbox rendering, version 0.6

Tested on the complete Defilade 0.1.261, DefiladeSE 1.1.3, Godot 4.7.1, Forward+, RTX 4080 SUPER. Separate staged processes ran the same fixture in the [live guide](../docs/LIVE.md). Only the candidate loaded Israel 0.20.1. Both hosts used the same measurement bridge. The game used its own renderer and desert map, seed 451206. The UI was hidden. Camera size 48, 3440 × 1440 viewport. Internal scaling was left to the host and checked between runs. This is a fixed formation with paused simulation. It measures the cost of the appearance change. Combat, the network and presented frame rates were outside this test.

Each side had 32 West infantry and eight vehicles. The stock process had zero replacement markers. The other process confirmed 32 replacement infantry and eight vehicle nodes including two Merkavas, one Namer IFV, two Eitans, one Machbet, one M113 and one D9. Five rounds of 360 intervals followed 120 warm-up frames apiece. The table shows median round values. The difference in the high percentiles is small and the experiment does not establish a change in stutter.

| Metric | West | Israel |
| --- | ---: | ---: |
| Mean interval, ms | 2.1039 | 2.2686 |
| P95, ms | 2.652 | 2.635 |
| P99, ms | 2.876 | 2.914 |
| Viewport GPU, ms | 1.894 | 2.107 |
| Viewport CPU, ms | 0.768 | 0.897 |
| Visible draws | 555 | 746 |
| Visible primitives | 1,711,200 | 2,161,907 |
| Total draws | 1,432 | 1,820 |
| Texture monitor, bytes | 5,644,304,384 | 6,261,140,480 |
| Video memory monitor, bytes | 5,985,860,144 | 6,668,320,528 |

West mean intervals were 2.0684, 2.1118, 2.1169, 2.1039 and 2.0297 ms. Israel ran at 2.3032, 2.2645, 2.2686, 2.2736 and 2.2677 ms. The candidate used 191 more visible draws and 450,707 more primitives. The aggregate figures cannot assign the extra cost to individual models. Inspect material passes, attached geometry and texture residency first.

The first exploratory run retained menu overlays and was excluded. The matched pair used separate launches, Israel first. Changing transient markers, loading, driver caching and clocks remain possible confounders. The selection probe had no supported fields in this mode. A separate live import of a rigid nine-mesh asset exercised 14 node-added events, 39 ticks, two matching snapshots and a 14,028-triangle viewport. These results are local observations.
