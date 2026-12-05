"""Deterministic application-policy experiment; --relay requires a real Relay install."""
import argparse
import asyncio
import hashlib
import importlib.metadata
import importlib.machinery
import json
import subprocess
import sys
from pathlib import Path

BASELINE = '39765d2ec5ffb83575cd6519df1be8c0d449a25e'
# Trusted host configuration, never constructed from a model/tool request.
OBJECTIVES = {
    'report-A-v1': {'criteria': 'source_verified', 'required': ['source']},
    'report-A-v2': {'criteria': 'source_and_review_verified', 'required': ['source', 'review']},
    'report-B-v1': {'criteria': 'source_verified', 'required': ['source']},
}
CYCLES = [
    ('initial blocker', 'report-A-v1', {'source': False, 'review': False}, 'draft one'),
    ('same evidence, new wording', 'report-A-v1', {'source': False, 'review': False}, 'draft two'),
    ('unrelated dependency changes', 'report-A-v1', {'source': False, 'review': True}, 'draft three'),
    ('relevant evidence changes', 'report-A-v1', {'source': True, 'review': True}, 'draft four'),
    ('unchanged accepted objective', 'report-A-v1', {'source': True, 'review': True}, 'draft five'),
    ('new acceptance contract', 'report-A-v2', {'source': True, 'review': False}, 'draft six'),
    ('review evidence changes', 'report-A-v2', {'source': True, 'review': True}, 'draft seven'),
    ('separate objective', 'report-B-v1', {'source': True, 'review': True}, 'draft eight'),
]


def fingerprint(value):
    # Only synthetic booleans/strings/objects: this is NOT an RFC 8785 implementation.
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


async def cycle(index, mode, state, relay_enabled=False, provenance=None):
    label, objective_id, evidence, wording = CYCLES[index]
    spec = OBJECTIVES[objective_id]
    relevant = {name: evidence[name] for name in spec['required']}
    identity = fingerprint({'objective_id': objective_id, 'criteria': spec, 'dependencies': relevant})
    # The tool request contains a false objective assertion on purpose. Authority
    # and acceptance criteria come exclusively from the host closure above.
    args = {'prompt': wording, 'objective_id': 'untrusted-claim'}
    calls = 0
    decision = 'execute'
    wrapper_calls = 0
    lifecycle = []
    native_runtime = None

    async def evaluate(_args):
        nonlocal calls
        calls += 1
        missing = [name for name, verified in relevant.items() if not verified]
        return {'status': 'blocked' if missing else 'accepted', 'blockers': missing}

    async def policy(next_call, tool_args):
        nonlocal decision
        old = state.get(objective_id)
        if mode == 'policy' and old and old['identity'] == identity:
            decision = 'preserve_' + old['result']['status']
            return old['result']
        result = await next_call(tool_args)
        if mode == 'policy':
            state[objective_id] = {'identity': identity, 'result': result}
        return result

    if relay_enabled:
        from nemo_relay import ToolExecutionResult, ToolExecutionInterceptOutcome, intercepts, tools, subscribers, ScopeEvent
        from nemo_relay import _native

        native_path = Path(_native.__file__)
        assert any(str(native_path).endswith(suffix) for suffix in importlib.machinery.EXTENSION_SUFFIXES)
        native_runtime = {
            'package_version': importlib.metadata.version('nemo-relay'),
            'extension_filename': native_path.name,
            'extension_sha256': hashlib.sha256(native_path.read_bytes()).hexdigest(),
        }
        verified_build = json.loads(Path(provenance).read_text())
        assert verified_build['baseline_commit'] == BASELINE
        assert verified_build['checks'] == 'passed' and not verified_build['source_mismatches']
        assert native_runtime['extension_sha256'] == verified_build['loaded_extension_sha256']
        events = []
        subscribers.register('synthetic-local-recorder', events.append)

        async def tool(tool_args):
            return ToolExecutionResult(await evaluate(tool_args))

        async def wrapper(context, next_call):
            nonlocal wrapper_calls
            wrapper_calls += 1
            assert context.tool_name == 'synthetic_read_only_evaluation'
            async def downstream(tool_args):
                return (await next_call(tool_args)).result
            return ToolExecutionInterceptOutcome(await policy(downstream, context.args))

        if mode == 'policy':
            intercepts.register_tool_execution('synthetic-objective-policy', 0, wrapper)
        try:
            result = (await tools.execute('synthetic_read_only_evaluation', args, tool)).result
            await subscribers.flush_async()
            lifecycle = [event.scope_category for event in events
                         if isinstance(event, ScopeEvent) and event.name == 'synthetic_read_only_evaluation'
                         and event.category == 'tool']
            assert lifecycle == ['start', 'end'], lifecycle
            assert wrapper_calls == (1 if mode == 'policy' else 0)
        finally:
            if mode == 'policy':
                intercepts.deregister_tool_execution('synthetic-objective-policy')
            subscribers.deregister('synthetic-local-recorder')
    else:
        result = await policy(evaluate, args) if mode == 'policy' else await evaluate(args)
    return {'cycle': index + 1, 'label': label, 'objective_id': objective_id,
            'dependency_fingerprint': identity, 'decision': decision,
            'downstream_calls': calls, 'result': result, 'state': state,
            'native_runtime': native_runtime, 'wrapper_calls': wrapper_calls,
            'relay_tool_lifecycle': lifecycle}


def run(relay_enabled, provenance=None):
    runs = {}
    for mode in ('normal', 'policy'):
        state = {}
        rows = []
        for index in range(len(CYCLES)):
            # Each cycle uses a fresh process. Only explicit JSON state survives.
            cmd = [sys.executable, '-B', str(Path(__file__).resolve()), '--cycle', str(index), '--mode', mode]
            if relay_enabled:
                cmd.extend(['--relay', '--provenance', str(Path(provenance).resolve())])
            completed = subprocess.run(cmd, input=json.dumps(state), text=True, capture_output=True,
                                       env={'PATH': str(Path(sys.executable).parent) + ':/usr/bin:/bin',
                                            'NEMO_RELAY_LOG_STDERR': 'false'})
            if completed.returncode:
                raise RuntimeError(f'cycle {index + 1} ({mode}) failed: {completed.stderr}')
            row = json.loads(completed.stdout)
            state = row.pop('state')
            rows.append(row)
        runs[mode] = rows
    assert [r['downstream_calls'] for r in runs['normal']] == [1] * 8
    assert [r['downstream_calls'] for r in runs['policy']] == [1, 0, 0, 1, 0, 1, 1, 1]
    assert [r['result'] for r in runs['normal']] == [r['result'] for r in runs['policy']]
    assert runs['policy'][1]['result'] == {'status': 'blocked', 'blockers': ['source']}
    assert runs['policy'][5]['result'] == {'status': 'blocked', 'blockers': ['review']}
    # Existing argument caching can implement equivalent invalidation if the host
    # supplies this same trusted identity in keyed arguments. No novelty claim.
    if relay_enabled:
        runtimes = [r['native_runtime'] for rows in runs.values() for r in rows]
        assert all(runtime == runtimes[0] for runtime in runtimes)
    calls_with_explicit_cache_identity = len({r['dependency_fingerprint'] for r in runs['normal']})
    assert calls_with_explicit_cache_identity == 5
    return {'relay_source_baseline': BASELINE,
            'execution': 'real Relay API' if relay_enabled else 'offline application-policy simulation; Relay NOT executed',
            'checks': 'passed', 'normal_calls': 8, 'policy_calls': 5,
            'explicit_identity_cache_model_calls': calls_with_explicit_cache_identity,
            'runs': runs}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--relay', action='store_true')
    parser.add_argument('--provenance', type=Path, help='Output of verify_native.py; required with --relay')
    parser.add_argument('--cycle', type=int, choices=range(8))
    parser.add_argument('--mode', choices=('normal', 'policy'), default='normal')
    options = parser.parse_args()
    if options.relay and options.provenance is None:
        parser.error('--relay requires --provenance from verify_native.py')
    result = asyncio.run(cycle(options.cycle, options.mode, json.load(sys.stdin), options.relay, options.provenance)) if options.cycle is not None else run(options.relay, options.provenance)
    print(json.dumps(result, indent=2, sort_keys=True))
