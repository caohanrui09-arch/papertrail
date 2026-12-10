"""Build the redacted replay data for the static multi-agent page.

Quotes and document identities are replaced: the frozen 10k catalog cannot be
redistributed, but the decision/verification structure can be shown publicly.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/replay.json'
QUOTE_PLACEHOLDER = '（原文摘录已脱敏）'


def load(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding='utf8'))


def clip(text: object, limit: int = 160) -> str:
    value = ' '.join(str(text or '').split())
    return value[:limit] + ('…' if len(value) > limit else '')


class Anon:
    def __init__(self) -> None:
        self.mapping: dict[str, str] = {}

    def doc(self, doc_id: object) -> str:
        key = str(doc_id)
        if key not in self.mapping:
            self.mapping[key] = f'论文 {len(self.mapping) + 1}'
        return self.mapping[key]


def multi_agent_a() -> dict:
    value = load('data/stage100/result.json')
    rows = []
    for row in value['results']:
        anon = Anon()
        meta = row['metadata']
        board = meta['blackboard']
        rows.append({
            'task': row['task_id'], 'completed': row['completed_protocol'],
            'seconds': row['seconds'], 'calls': meta['model_calls'],
            'query': clip(board.get('query'), 80),
            'papers': [anon.doc(paper) for paper in board.get('papers') or []],
            'read': anon.doc(board.get('read_doc')) if board.get('read_doc') else None,
            'events': [{'role': event['role'], 'action': event['action'],
                        'ok': event['ok'], 'error': clip(event.get('error'), 120)} for event in meta['role_events']],
            'errors': [{'role': error['role'], 'error': clip(error['error'], 120)} for error in board.get('errors') or []],
            'answer': clip((row.get('answer') or {}).get('answer'), 140),
            'citations': len((row.get('answer') or {}).get('citations') or []),
        })
    return {'title': '多 Agent A：检索 / 阅读 / 分析', 'rows': rows}


def multi_agent_b() -> dict:
    value = load('data/stage103/result.json')
    row = value['results'][0]
    anon = Anon()
    meta = row['metadata']
    read_doc = (meta.get('blackboard') or {}).get('read_doc')
    read_label = anon.doc(read_doc) if read_doc else '论文 1'
    return {
        'title': '多 Agent B：规划 / 执行 / 校验（含硬检查与修订）',
        'task': row['task_id'], 'completed': row['completed_protocol'],
        'seconds': row['seconds'], 'calls': meta['model_calls'],
        'plan': [clip(item, 120) for item in (meta.get('plan') or {}).get('subquestions') or []],
        'answers': [{'question': clip(item['question'], 120), 'answer': clip(item['answer'], 140),
                     'quote': f"{read_label} · 引句 {item['quote_index'] + 1}"} for item in meta.get('answers') or []],
        'checks': [{'question': clip(item['question'], 120), 'failures': item['failures'],
                    'initial_failures': item.get('initial_failures') or [],
                    'warnings': item.get('warnings') or [], 'revised': bool(item.get('revised'))}
                   for item in meta.get('checks') or []],
        'verdict': {'supported': bool((meta.get('verdict') or {}).get('supported')),
                    'reason': clip((meta.get('verdict') or {}).get('reason'), 160)},
        'verdict_checks': meta.get('verdict_checks') or [],
        'answer': clip((row.get('answer') or {}).get('answer'), 140),
    }


def constrained_batch() -> dict:
    value = load('data/stage88-batch/result.json')
    rows = []
    for row in value['results']:
        meta = row.get('metadata') or {}
        rejected = sum(1 for event in meta.get('proposal_events') or [] if event.get('charged') is False)
        parse_errors = sum(1 for step in meta.get('steps') or []
                           if (step.get('error') or {}).get('type') == 'AgentParsingError')
        rows.append({'task': row['task_id'], 'completed': row['completed_protocol'],
                     'seconds': row['seconds'], 'calls': (meta.get('llm_usage') or {}).get('calls'),
                     'steps': len((row.get('trace') or {}).get('trace') or []), 'rejected': rejected,
                     'parse_errors': parse_errors})
    return {'title': '约束解码批次（4 任务 × 2 次）', 'rows': rows,
            'completed': sum(1 for row in rows if row['completed']), 'runs': len(rows)}


def comparison() -> dict:
    job_file = ROOT.parent / 'compare-job-id.txt'
    if not job_file.exists():
        return {'title': '三策略对比', 'rows': []}
    job = job_file.read_text().strip()
    value = load(f'data/stage77-lab/{job}/result.json')
    rows = []
    for row in value['results']:
        usage = (row.get('metadata') or {}).get('llm_usage') or {}
        rows.append({'policy': row['policy'], 'completed': row['completed_protocol'],
                     'calls': usage.get('calls', 0),
                     'tokens': (usage.get('input_tokens') or 0) + (usage.get('output_tokens') or 0),
                     'seconds': round(row['seconds'], 1)})
    return {'title': '同一任务的三策略对比', 'rows': rows}


def main() -> None:
    data = {
        'generated_from': 'local run artifacts, quotes and document ids removed',
        'multi_agent_a': multi_agent_a(),
        'multi_agent_b': multi_agent_b(),
        'constrained': constrained_batch(),
        'comparison': comparison(),
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    print('wrote', OUT.relative_to(ROOT), OUT.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
