# Jump ’n Bump for Vector-06C

## From issue to main

1. **Scope.** Use [GitHub Issues](https://github.com/top4ek/jumpnbump-vector06c/issues) as the sole queue and evidence log. Read the issue and its blockers. Write new issues in English with one independently verifiable outcome, scope, acceptance scenario, verification method, milestone, area and priority (P0 first, then P1, P2). Milestones group work; they do not impose execution order.
2. **Discoveries.** Search for duplicates, then file a separate issue immediately for each newly discovered problem outside scope. Link it to the discovery and mark every dependent issue as blocked by it. Resolve prerequisites before resuming dependent work. Do not silently expand the current PR.
3. **Isolation.** Fetch `origin/main`. Use one branch and worktree from that tip per implementation issue. Run independent tickets in parallel only when code, data ownership and memory budgets do not overlap. Leave the shared checkout on its current branch. For research without file changes, record the evidence and decision in the issue.
4. **Verification.** Follow the [build instructions](README.md#сборка) and prepare the [local archive](README.md#происхождение) separately in each worktree. Record tool versions, ROM hash, scenario, commands, observed result and unverified paths in the issue. For defects retain before/after evidence. Run affected `make check-*` targets; use `make check` for shared emulator changes. Cover 2 and 3 players on both layouts when input, timing or display is affected. Include frames for visual changes and matched measurements for performance changes.
5. **Integration.** Commit and push the verified branch. Open one PR to `main` closing only its issue. If the base moves, verify the combined result. Automatically merge when acceptance evidence is complete and all required local and remote checks pass on the current head. Never merge partial or failing work; report the blocker instead.
6. **Sync.** Confirm the merged PR head matches the task branch. Fetch `origin/main`, fast-forward a clean shared checkout on `main` and verify matching tips. Preserve and report local changes, divergence or a different checkout branch.
7. **Cleanup.** Before handoff or the next ticket, remove your temporary files and, from outside the worktree, use `git worktree remove` on your clean merged worktree. Retire its merged local and remote branches and verify absence with `git worktree list` and branch listings. Preserve dirty, locked or unrelated worktrees and report any remaining task path and reason.

## Target and artifacts

- Stock 8080-compatible Vector-06C, 3 MHz, 64 KiB, no peripherals. First release: one arena, 2–3 players, two layouts. Preserve signed 16.16 physics independent of rendering, nonblocking VI53 effects and the 352×256 logical arena unless explicitly revisited in an issue.
- Prioritize correct mechanics, responsive controls, stable motion, readability, sound, then decoration. Revisit tradeoffs with measurements. No fixed FPS requirement. Emulation cannot establish hardware ghosting, tearing or audio quality.
- Use system `v6asm` and `v6emul` from `PATH`. Keep `build/`, `vendor/jnb-src.zip`, local captures and private notes out of commits. Keep private paths out of GitHub.
- **Before committing game source, shipping assets or generator changes:** keep the ROM out of Git until affirmative [redistribution clearance](https://github.com/top4ek/jumpnbump-vector06c/issues/4) for all inputs. Issue closure alone is not clearance. After clearance, rebuild with `make -B all`, run the affected checks, copy `build/jumpnbump.rom` to `jumpnbump.rom` beside `README.md`, and run `cmp build/jumpnbump.rom jumpnbump.rom`. Include the updated root ROM in the **same commit** as the source changes. If identical to the tracked ROM, record the matching hash instead.

## Read before working on

- [Assembler, listing or ROM startup](.agents/skills/vector-toolchain/SKILL.md)
- [IPC, key injection or frame capture](.agents/skills/vector-emulator-debug/SKILL.md)
- [Gameplay bug, collision or input regression](.agents/skills/vector-emulator-repro/SKILL.md)
- [Instruction selection or hot loop changes](.agents/skills/vector-8080-optimization/SKILL.md)
- [ROM size, stack or RAM layout](.agents/skills/vector-memory/SKILL.md)
- [Cycle budget, latency or visible cadence](.agents/skills/vector-performance/SKILL.md)
- [Bitplanes, sprite overlap, pose or HUD damage](.agents/skills/vector-rendering/SKILL.md)
- [VI53 effect timing or silence](.agents/skills/vector-audio/SKILL.md)
