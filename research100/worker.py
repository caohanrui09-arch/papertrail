"""Run the code-orchestrated multi-agent pipeline over a task spec."""
import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--events', required=True)
    parser.add_argument('--port', type=int, default=8802)
    parser.add_argument('--mode', choices=['a', 'b'], default='a')
    parser.add_argument('--model', default=str(ROOT / '.cache/models/Qwen2.5-1.5B-Instruct'))
    args = parser.parse_args()

    spec = json.loads(Path(args.input).read_text(encoding='utf8'))
    runs = int(spec.get('runs', 1))
    output = Path(args.output)
    events = Path(args.events)
    events.parent.mkdir(parents=True, exist_ok=True)

    def emit(kind: str, payload: dict) -> None:
        with events.open('a', encoding='utf8') as handle:
            handle.write(json.dumps({'kind': kind, 'utc': time.time(), **payload}, ensure_ascii=False) + '\n')

    from research100.orchestrator import MultiAgentLab
    emit('model_loading', {'model': args.model})
    lab = MultiAgentLab(model_id=args.model, port=args.port)
    emit('model_ready', {})
    results = []
    for task in spec['tasks']:
        for index in range(runs):
            emit('run_started', {'task_id': task['id'], 'run': index})
            result = lab.run(task) if args.mode == 'a' else lab.run_plan_execute_verify(task)
            results.append(result)
            output.write_text(json.dumps({'complete': False, 'results': results}, ensure_ascii=False, indent=2), encoding='utf8')
            emit('run_completed', {'task_id': result['task_id'], 'completed': result['completed_protocol'],
                                   'seconds': result['seconds'], 'errors': len(result['metadata']['blackboard']['errors'])})
    output.write_text(json.dumps({'complete': True, 'results': results}, ensure_ascii=False, indent=2), encoding='utf8')
    emit('job_finished', {'results': len(results)})


if __name__ == '__main__':
    main()
