"""Score the multi-agent prototype against the single-agent baseline on the same tasks."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'data/stage100/result.json'
    value = json.loads(path.read_text(encoding='utf8'))
    rows = value['results']
    print(f"runs: {len(rows)}  completed: {sum(1 for r in rows if r['completed_protocol'])}/{len(rows)}")
    for row in rows:
        meta = row['metadata']
        errors = meta['blackboard']['errors']
        print(f"- {row['task_id']}: completed={row['completed_protocol']} seconds={row['seconds']} "
              f"calls={meta['model_calls']} role_errors={len(errors)}")
        for error in errors[:3]:
            print(f"    {error['role']}/{error['action']}: {error['error'][:140]}")


if __name__ == '__main__':
    main()
