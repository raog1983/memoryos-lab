"""Matched retrieval ablation; deliberately not a market/product benchmark."""
import json
import os
from pathlib import Path
import subprocess
import sys


def summarize(results):
    rows=results['turns']
    return {'n':len(rows),'decision_correct':sum(x['decision_correct'] for x in rows),
        'answer_correct':sum(x['answer_correct'] for x in rows),
        'current_recovered':sum(x['current_recovered'] for x in rows),
        'stale_cited':sum(x['stale_cited'] for x in rows),
        'unsupported_citation':sum(x['unsupported_citation'] for x in rows),
        'input_tokens':sum(x['input_tokens'] for x in results['usage']),
        'output_tokens':sum(x['output_tokens'] for x in results['usage'])}


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--preflight',action='store_true')
    parser.add_argument('--repeats',type=int,default=1)
    args=parser.parse_args()
    if not 1 <= args.repeats <= 10: parser.error('repeats must be 1..10')
    missing=[k for k in ('DATABASE_URL','OPENAI_API_KEY','OPENAI_MODEL') if not os.getenv(k)]
    print(json.dumps({'status':'blocked' if missing else 'configured_not_verified',
        'missing':missing,'cases_per_arm':30,'arms':2,'repeats':args.repeats,
        'generation_calls':120*args.repeats,'max_output_tokens_per_call':1500}))
    if args.preflight: return
    if missing: raise SystemExit(2)
    out=Path('comparison_results');out.mkdir(exist_ok=True)
    aggregates=[]
    for repeat in range(args.repeats):
        # Alternate arm order; independent schemas and model calls.
        modes=('current','history') if repeat%2==0 else ('history','current')
        for mode in modes:
            destination=out/f'{mode}_{repeat}.json'
            env=dict(os.environ,MEMORY_MODE=mode,RESULT_PATH=str(destination.resolve()))
            subprocess.run([sys.executable,str(Path(__file__).with_name('agent_experiment.py'))],env=env,check=True)
            result=json.loads(destination.read_text())
            aggregates.append({'repeat':repeat,'mode':mode,**summarize(result)})
            (out/'summary.json').write_text(json.dumps({'status':'executed',
                'limits':'Exploratory retrieval ablation, not statistical superiority or paid adoption.',
                'runs':aggregates},indent=2))

if __name__=='__main__': main()
