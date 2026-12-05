# Relay objective continuity: verified native experiment

AI-assisted personal research prepared with Codex on December 5, 2026. This is an application-policy example, not an NVIDIA submission, a new Relay capability, or a novelty claim.

**The experiment passed against the actual Relay baseline `39765d2ec5ffb83575cd6519df1be8c0d449a25e`, built from source into an isolated Python environment.** The native run used real execution intercepts and lifecycle subscribers. Network access was denied for verification and every execution cycle.

## What the comparison demonstrates

A trusted host can preserve an objective's prior blocker or accepted result across separate execution processes, then reevaluate when a relevant dependency, acceptance contract, or objective identity changes. The normal Relay path evaluates the callback on every cycle. The policy path uses Relay's existing execution intercept to skip the callback when the trusted identity is unchanged.

| Cycle | Change | Normal evaluations | Policy evaluations | Result |
| --- | --- | ---: | ---: | --- |
| 1 | Initial missing source | 1 | 1 | blocked: source |
| 2 | New wording, same evidence | 1 | 0 | preserved blocked: source |
| 3 | Unrelated review flag changes | 1 | 0 | preserved blocked: source |
| 4 | Relevant source becomes verified | 1 | 1 | accepted |
| 5 | Accepted objective unchanged | 1 | 0 | preserved accepted |
| 6 | New version of acceptance contract | 1 | 1 | blocked: review |
| 7 | Required review becomes verified | 1 | 1 | accepted |
| 8 | Separate objective ID | 1 | 1 | accepted |

All returned results match: **8 downstream evaluations on the normal path, 5 with the policy.** Both paths still emit Relay tool start/end events for every cycle, including the three policy calls that skip downstream execution. Skipping the evaluator does not eliminate the managed Relay call.

These are synthetic operation counts, not measured model costs, tokens, latency, profitability, or real agent outcomes. No model was used.

## Native verification evidence

- Every one of the **2,231 tracked source files** was checked against the pinned Git tree. No source mismatches remained.
- All **60 installed Python wrappers** matched the source snapshot byte-for-byte.
- The loaded native extension matched the compiled wheel's extension byte-for-byte. Its SHA-256 is `712aa8e28c9adebe062d863324c6e87def812a533e114c4deca778738a7bcbb5`.
- Each native run used **16 fresh execution processes**, eight per comparison path. Only explicit JSON application state passed between cycles.
- Assertions checked downstream counts, equivalent outcomes, preserved source/review blockers, intercept invocation, and **16 tool start/end lifecycles per run**.
- A second native run produced byte-for-byte identical results. Native decisions and results were also compared with the offline control.
- Runtime verification ran under macOS `sandbox-exec` with `(deny network*)`, with a minimal process environment. A connection-denial probe returned permission denied.

See `native-results.json`, `native-provenance.json`, and `native-build.json`. `results.json` is the separately labeled offline control. The package reports version `1.0.0`; that version alone does not identify the source commit. The source checks and local build record establish the tested baseline. Binary hashes identify this build and are not a promise that another compiler path produces an identical binary.

## Existing behavior and overlap

Relay already supplies the execution middleware used here. Targeted inspection did not find a built-in objective registry with this exact application contract, but absence from these searches is not proof of absence.

At plugins baseline `1a5d73e770f89c1c28132ca491d00a9be400bb92`, existing tool-cache keys include tool name, version, arguments, namespace, skipped-argument policy, and error policy. A host that supplies the same trusted objective/criteria/dependency identity in keyed arguments can obtain equivalent suppression with existing caching. The experiment includes a set-cardinality cache model that gives the same count of 5 evaluations; it does **not** execute NVIDIA's response-cache plugin.

Prior findings supplied by the owner—adaptive cache governor, fail-closed guards, execution intercepts, normalized keys, TTL, tool versions, and record/replay—were retained as established overlap. Targeted issue/PR searches and portfolio checks are recorded in `overlap-evidence.json`. No claim is made about every branch, private roadmap, plugin, or application.

## Policy and trust boundary

`OBJECTIVES` is fixed host configuration. The host selects objective identity and required evidence from deterministic fixtures. Request arguments deliberately contain a false objective assertion, which is ignored. The signature includes objective ID, acceptance contract, and only relevant dependency values. An unchanged signature preserves the exact prior result and blockers; a changed signature triggers evaluation. Acceptance-contract revisions use explicit objective revisions.

The evaluator only checks synthetic boolean evidence flags. It does not validate real evidence. State is trusted input from the parent process, and the host closure is responsible for the objective mapping. This example does not authenticate external callers or harden a production registry against forged state.

## Reproduce

Offline control, Python 3.11 or later, standard library only:

```sh
python3 -B experiment.py
```

The isolated native-build script targets the tested **macOS x86_64** platform. It requires Python 3.11+, Git, curl, and an existing C/C++ toolchain. It downloads public source/build dependencies and can consume several gigabytes while compiling:

```sh
bash reproduce-native.sh
```

The script keeps source, Rust toolchain, Python environment, build tools, and caches under the ignored `.native-work` folder. It does not modify shell profiles or install global packages. It pins Rust 1.96.1, maturin 1.16.0, Protocol Buffers 31.1, and Buf 1.75.0; Rust dependencies use the baseline's `Cargo.lock` with `--locked`. Buf exports the schema revision pinned by the baseline's `buf.lock`. After building, the script verifies source and the installed extension before running the comparison twice with network access denied.

The recorded run used equivalent commands with a local `git archive` source snapshot and separate task work directories. The standalone script was syntax checked; a second clean build through that script has not been performed. Git's archive conversion made one Windows `.cmd` fixture CRLF; its exact pinned blob was restored before final source verification. No runtime source patch was required.

For an already built baseline, first run `verify_native.py` with `--source`, `--git-repository`, and `--wheel`, saving its JSON output. Then run:

```sh
/path/to/isolated/python -B experiment.py --relay --provenance /path/to/native-provenance.json
```

Native mode requires that provenance record and checks that its baseline and extension hash match the loaded extension. No fake Relay module or native shim is supplied.

## Limits

No complete Relay regression suite was run because Relay source was not modified. Verification is the focused experiment and source/build provenance checks. No response-cache plugin execution, concurrent/distributed single-flight behavior, crash-safe persistence, atomic state update, expiry, dependency discovery, evidence freshness, retries, partial evidence recovery, eviction, adversarial-state defense, or side-effect safety was demonstrated. Parent-mediated JSON handoff demonstrates continuity between processes, not production persistence. The fixture's JSON hash is not RFC 8785 canonicalization.

## Source pointers

- [Relay baseline](https://github.com/NVIDIA/NeMo-Relay/tree/39765d2ec5ffb83575cd6519df1be8c0d449a25e)
- [Python execution intercept API](https://github.com/NVIDIA/NeMo-Relay/blob/39765d2ec5ffb83575cd6519df1be8c0d449a25e/python/nemo_relay/intercepts.py#L122)
- [Python tools API](https://github.com/NVIDIA/NeMo-Relay/blob/39765d2ec5ffb83575cd6519df1be8c0d449a25e/python/nemo_relay/tools.py#L156)
- [Native execution-chain dispatch](https://github.com/NVIDIA/NeMo-Relay/blob/39765d2ec5ffb83575cd6519df1be8c0d449a25e/crates/runtime/src/api/tool.rs#L1052)
- [Tool cache key source](https://github.com/NVIDIA/NeMo-Relay-Plugins/blob/1a5d73e770f89c1c28132ca491d00a9be400bb92/plugins/response-cache-plugin/src/key.rs)
- [Tool cache execution source](https://github.com/NVIDIA/NeMo-Relay-Plugins/blob/1a5d73e770f89c1c28132ca491d00a9be400bb92/plugins/response-cache-plugin/src/tool.rs)

## Scope and publication

The owner authorized native verification before GitHub publication and then inclusion in the main portfolio. The verified experiment is included on the `main` branch of `ikram29ali-eng/ai-engineering-portfolio.`, under `experiments/relay-objective-continuity/`, with an entry in the portfolio README. The original verified research snapshot remains at commit `d7fdeb30124fc94483e46310ffc52a4bffeaeb40` on `research/relay-objective-policy`. The executable experiment and verification evidence are unchanged from that snapshot.

No NVIDIA issue, PR, upstream push, or external message was made. No paid model call, global installation, credential change, or change to Ali’A, live agents, Docker services, or production occurred. The compiled wheel and dependency caches remain local and are not included in the GitHub deliverable.
