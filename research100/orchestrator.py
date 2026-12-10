"""Code-orchestrated multi-agent pipeline: retrieval -> reading -> analysis.

The orchestrator is deterministic; each sub-agent makes exactly one constrained
decision and hands its result to the shared blackboard. No free-form delegation.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.cache/decoder-deps'))

from gsearch.unified_agent import ToolClient
from research100.blackboard import Blackboard
from research100.checks import check_answer, check_verdict, warnings
from research100.roles import (analyst_messages, analyst_schema, planner_messages, planner_schema,
                               reader_messages, reader_schema, retriever_messages, retriever_schema,
                               revision_messages, verifier_messages, verifier_retry_messages,
                               verifier_schema)

MODEL_DIR = ROOT / '.cache/models/Qwen2.5-1.5B-Instruct'
MAX_ATTEMPTS = 2


class MultiAgentLab:
    def __init__(self, model_id: str = str(MODEL_DIR), port: int = 8802):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from lmformatenforcer import JsonSchemaParser
        from lmformatenforcer.integrations.transformers import build_transformers_prefix_allowed_tokens_fn

        self.torch = torch
        self.parser = JsonSchemaParser
        self.prefix_builder = build_transformers_prefix_allowed_tokens_fn
        use_cuda = torch.cuda.is_available()
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        if use_cuda:
            self.model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.bfloat16, device_map='cuda')
        else:
            self.model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.float32).to('cpu')
        self.port = port
        self.calls = 0
        self._prefix_cache: dict[str, object] = {}

    def generate(self, messages: list[dict], schema: dict, max_new_tokens: int = 180) -> str:
        key = json.dumps(schema, sort_keys=True)
        prefix = self._prefix_cache.get(key)
        if prefix is None:
            prefix = self.prefix_builder(self.tokenizer, self.parser(schema))
            self._prefix_cache[key] = prefix
        prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(prompt, return_tensors='pt').to(self.model.device)
        with self.torch.no_grad():
            out = self.model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False,
                                      prefix_allowed_tokens_fn=prefix)
        self.calls += 1
        return self.tokenizer.decode(out[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True)

    def _role(self, board: Blackboard, role: str, messages: list[dict], schema: dict,
              validate) -> object | None:
        """One role, at most MAX_ATTEMPTS constrained decisions; returns the validated value."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            raw = self.generate(messages, schema)
            try:
                value = json.loads(raw)
                validate(value)
            except (ValueError, json.JSONDecodeError) as error:
                board.fail(role, f'attempt {attempt}', f'{type(error).__name__}: {error} | raw={raw[:160]}')
                continue
            board.record(role, f'attempt {attempt}', value)
            return value
        return None

    def run(self, task: dict) -> dict:
        started = time.perf_counter()
        board = Blackboard(task=task)
        calls_before = self.calls
        client = ToolClient(task, port=self.port)
        trace: list[dict] = []

        def call(name: str, **arguments) -> dict | None:
            try:
                result = client.call(name, **arguments)
            except (ValueError, KeyError) as error:
                board.fail('tool', name, f'{type(error).__name__}: {error}')
                return None
            trace.append({'tool': name, 'arguments': arguments, 'result': result})
            return result

        # 1) retrieval sub-agent
        decision = self._role(board, 'retriever', retriever_messages(task), retriever_schema(),
                              lambda value: _check_query(value))
        if decision:
            result = call('search_papers', query=decision['query'], k=decision['k'])
            if result is not None:
                board.query = decision['query']
                board.papers = list(result.get('papers') or [])

        # 2) reading sub-agent
        if board.papers:
            candidates = [paper['doc_id'] for paper in board.papers]
            decision = self._role(board, 'reader', reader_messages(task, board.papers),
                                  reader_schema(candidates), lambda value: _check_doc(value, candidates))
            if decision:
                result = call('read_paper', doc_id=decision['doc_id'])
                if result is not None:
                    board.read_doc = result.get('doc_id')
                    board.abstract = result.get('abstract') or ''
                    board.quotes = list(result.get('quotes') or [])

        # 3) analysis sub-agent
        if board.read_doc and board.quotes:
            decision = self._role(board, 'analyst', analyst_messages(task, {'title': ''}, board.quotes),
                                  analyst_schema(len(board.quotes) - 1),
                                  lambda value: _check_answer(value, len(board.quotes)))
            if decision:
                board.answer = decision['answer'].strip()
                board.quote_index = decision['quote_index']

        completed = bool(board.answer) and board.quote_index is not None
        answer = None
        if completed:
            answer = {'answer': board.answer,
                      'citations': [{'doc_id': board.read_doc, 'quote_index': board.quote_index,
                                     'quote': board.quotes[board.quote_index].get('text'),
                                     'source_verified': True}]}
        return {'task_id': task['id'], 'policy': 'multi-agent-A', 'completed_protocol': completed,
                'answer': answer, 'error': None if completed else 'pipeline did not complete',
                'seconds': round(time.perf_counter() - started, 2),
                'trace': {'trace': trace}, 'metadata': {'blackboard': board.snapshot(),
                                                        'role_events': board.events,
                                                        'model_calls': self.calls - calls_before}}


    def run_plan_execute_verify(self, task: dict) -> dict:
        """B: plan -> execute the A roles -> verify the answers against their evidence."""
        started = time.perf_counter()
        board = Blackboard(task=task)
        calls_before = self.calls
        client = ToolClient(task, port=self.port)
        trace: list[dict] = []

        def call(name: str, **arguments) -> dict | None:
            try:
                result = client.call(name, **arguments)
            except (ValueError, KeyError) as error:
                board.fail('tool', name, f'{type(error).__name__}: {error}')
                return None
            trace.append({'tool': name, 'arguments': arguments, 'result': result})
            return result

        plan = self._role(board, 'planner', planner_messages(task), planner_schema(), _check_plan)
        decision = None
        if plan:
            decision = self._role(board, 'retriever', retriever_messages(task), retriever_schema(),
                                  lambda value: _check_query(value))
        if decision:
            result = call('search_papers', query=decision['query'], k=decision['k'])
            if result is not None:
                board.query = decision['query']
                board.papers = list(result.get('papers') or [])
        if board.papers:
            candidates = [paper['doc_id'] for paper in board.papers]
            decision = self._role(board, 'reader', reader_messages(task, board.papers),
                                  reader_schema(candidates), lambda value: _check_doc(value, candidates))
            if decision:
                result = call('read_paper', doc_id=decision['doc_id'])
                if result is not None:
                    board.read_doc = result.get('doc_id')
                    board.abstract = result.get('abstract') or ''
                    board.quotes = list(result.get('quotes') or [])

        answers: list[dict] = []
        if plan and board.read_doc and board.quotes:
            for index, subquestion in enumerate(plan['subquestions']):
                messages = analyst_messages({'instruction': subquestion}, {'title': ''}, board.quotes)
                decision = self._role(board, f'analyst[{index}]', messages,
                                      analyst_schema(len(board.quotes) - 1),
                                      lambda value: _check_answer(value, len(board.quotes)))
                if not decision:
                    break
                answers.append({'question': subquestion, 'answer': decision['answer'].strip(),
                                'quote_index': decision['quote_index']})

        checks = []
        for item in answers:
            quote_text = board.quotes[item['quote_index']].get('text', '')
            checks.append({'question': item['question'],
                           'failures': check_answer(item['question'], item['answer'], quote_text),
                           'warnings': warnings(item['question'], item['answer'], quote_text)})
        for index, item in enumerate(answers):
            if not checks[index]['failures']:
                continue
            messages = revision_messages(item['question'], item['answer'], checks[index]['failures'], board.quotes)
            checks[index]['initial_failures'] = list(checks[index]['failures'])
            decision = self._role(board, f'revision[{index}]', messages,
                                  analyst_schema(len(board.quotes) - 1),
                                  lambda value: _check_answer(value, len(board.quotes)))
            if decision:
                answers[index] = {'question': item['question'], 'answer': decision['answer'].strip(),
                                  'quote_index': decision['quote_index']}
                quote_text = board.quotes[decision['quote_index']].get('text', '')
                checks[index]['failures'] = check_answer(item['question'], answers[index]['answer'], quote_text)
                checks[index]['revised'] = True

        verdict = None
        if answers and plan and len(answers) == len(plan['subquestions']):
            verdict = self._role(board, 'verifier', verifier_messages(task, answers, board.quotes),
                                 verifier_schema(), _check_verdict)
        verdict_checks = check_verdict(answers, (verdict or {}).get('reason', '')) if verdict else ['no_verdict']
        if verdict and verdict['supported'] and verdict_checks:
            retry = self._role(board, 'verifier retry',
                               verifier_retry_messages(task, answers, board.quotes, verdict_checks),
                               verifier_schema(), _check_verdict)
            if retry:
                verdict = retry
            verdict_checks = check_verdict(answers, (verdict or {}).get('reason', ''))
        completed = (bool(verdict and verdict['supported']) and bool(plan)
                     and len(answers) == len(plan['subquestions'])
                     and all(not check['failures'] for check in checks)
                     and not verdict_checks)
        answer = None
        if completed:
            seen, citations = set(), []
            for item in answers:
                quote = board.quotes[item['quote_index']]
                key = (board.read_doc, item['quote_index'])
                if key in seen:
                    continue
                seen.add(key)
                citations.append({'doc_id': board.read_doc, 'quote_index': item['quote_index'],
                                  'quote': quote.get('text'), 'source_verified': True})
            answer = {'answer': ' '.join(item['answer'] for item in answers), 'citations': citations}
        return {'task_id': task['id'], 'policy': 'multi-agent-B', 'completed_protocol': completed,
                'answer': answer, 'error': None if completed else 'plan/verify did not complete',
                'seconds': round(time.perf_counter() - started, 2), 'trace': {'trace': trace},
                'metadata': {'blackboard': board.snapshot(), 'role_events': board.events,
                             'plan': plan, 'answers': answers, 'verdict': verdict, 'checks': checks,
                             'verdict_checks': verdict_checks,
                             'model_calls': self.calls - calls_before}}


def _check_plan(value: dict) -> None:
    if not isinstance(value, dict) or set(value) != {'subquestions'}:
        raise ValueError('planner must return subquestions')
    items = value['subquestions']
    if not isinstance(items, list) or not 2 <= len(items) <= 3:
        raise ValueError('need 2-3 subquestions')
    if any(not isinstance(item, str) or not item.strip() for item in items):
        raise ValueError('subquestions must be non-empty strings')


def _check_verdict(value: dict) -> None:
    if not isinstance(value, dict) or set(value) != {'supported', 'reason'}:
        raise ValueError('verifier must return supported and reason')
    if not isinstance(value['supported'], bool):
        raise ValueError('supported must be boolean')
    if not isinstance(value['reason'], str):
        raise ValueError('reason must be a string')


def _check_query(value: dict) -> None:
    if not isinstance(value, dict) or set(value) != {'query', 'k'}:
        raise ValueError('retriever must return query and k')
    if not isinstance(value['query'], str) or not value['query'].strip():
        raise ValueError('query must be a non-empty string')
    if type(value['k']) is not int or not 1 <= value['k'] <= 3:
        raise ValueError('k must be 1..3')


def _check_doc(value: dict, candidates: list[str]) -> None:
    if not isinstance(value, dict) or set(value) != {'doc_id'}:
        raise ValueError('reader must return doc_id')
    if value['doc_id'] not in candidates:
        raise ValueError('doc_id must be one of the returned papers')


def _check_answer(value: dict, quote_count: int) -> None:
    if not isinstance(value, dict) or set(value) != {'answer', 'quote_index'}:
        raise ValueError('analyst must return answer and quote_index')
    if not isinstance(value['answer'], str) or not value['answer'].strip():
        raise ValueError('answer must be non-empty')
    if type(value['quote_index']) is not int or not 0 <= value['quote_index'] < quote_count:
        raise ValueError('quote_index out of range')
