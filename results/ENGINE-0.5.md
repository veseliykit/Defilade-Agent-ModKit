# ModKit 0.5 • Runtime API measurements

## Installed host and release

Two full captures of Windows retail Defilade 0.1.261 with DefiladeSE 1.1.3 and Godot 4.7.1 produced the same snapshot ID. Capture used the startup scene with no active match. The normalized index contained 7,299 unique entries, including 6,612 game declarations, 629 selected native Godot declarations, 49 SDK members and nine documented SDK events. Both live runs exited successfully with the existing resource census warning. The second capture took 33,089 ms of command work. Verified reuse took 50 ms without launching the game. These internal times exclude Python startup and 301 ms and 276 ms of tokenization respectively.

The external index still matched all 101 indexed files in the Israeli Faction Mod 0.20.1 release. Static review found 83 references to 17 distinct methods and events across 16 GDScript files. All referenced identifiers were present in this snapshot. No older real host inventory was available. In a disposable copy we simulated a removed SDK method and one changed signature. The comparison detected both changes and the review identified five directly affected scripts and one downstream consumer. The actual game, mod and stored history were left unchanged.

## Grouped API lookup

The practical task was to retrieve eight exact declarations relevant to first-person camera and vehicle control. The method bodies, interaction with gameplay, input ownership and multiplayer were outside the experiment. No first-person mod was created.

| Workload | Eight separate CLI calls | One grouped call |
|---|---:|---:|
| Trial 1, elapsed seconds | 3.138 | 0.387 |
| Trial 2, elapsed seconds | 3.157 | 0.406 |
| Median elapsed seconds | 3.147 | 0.397 |
| Output tokens per task | 788 | 284 |
| Output bytes per task | 2,605 | 1,044 |

Grouping reduced elapsed time by **87.40%** and output tokens by **63.96%** on this machine. Both orders were tested. The benchmark checks the equality and ordering of the eight returned declarations. Time includes local Python and tokenizer startup, reading the existing snapshot and producing responses. The initial game capture and metrics query are excluded. Both workflows use ModKit 0.5 with local o200k_base token counting enabled. This measures a known set of identifiers, not open-ended investigation, end-to-end feature development or actual Codex billing.

Reproduce from a configured checkout with an existing snapshot and the optional [local tokenizer](../docs/INTELLIGENCE.md).

```powershell
python -B tests/benchmark_engine.py --root $root sdk.get_camera sdk.get_vehicles sdk.register_hotkey sdk.get_player_team event.vehicle_spawned event.match_ended follow_camera stop_follow_camera
```

[Measured responses](engine-0.5.json) · [Benchmark](../tests/benchmark_engine.py) · [Test log](unittest-0.5.txt) · [Usage and coverage](../docs/ENGINE.md)
