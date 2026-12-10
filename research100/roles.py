"""Role prompts and JSON schemas for the multi-agent prototypes."""
import json


def retriever_schema() -> dict:
    return {'type': 'object',
            'properties': {'query': {'type': 'string'},
                           'k': {'enum': [1, 2, 3]}},
            'required': ['query', 'k'], 'additionalProperties': False}


def reader_schema(doc_ids: list[str]) -> dict:
    return {'type': 'object',
            'properties': {'doc_id': {'enum': sorted(doc_ids)}},
            'required': ['doc_id'], 'additionalProperties': False}


def analyst_schema(max_quote: int) -> dict:
    return {'type': 'object',
            'properties': {'answer': {'type': 'string'},
                           'quote_index': {'enum': list(range(max_quote + 1))}},
            'required': ['answer', 'quote_index'], 'additionalProperties': False}


def planner_schema() -> dict:
    return {'type': 'object',
            'properties': {'subquestions': {'type': 'array', 'items': {'type': 'string'}}},
            'required': ['subquestions'], 'additionalProperties': False}


def verifier_schema() -> dict:
    return {'type': 'object',
            'properties': {'supported': {'type': 'boolean'}, 'reason': {'type': 'string'}},
            'required': ['supported', 'reason'], 'additionalProperties': False}


def retriever_messages(task: dict) -> list[dict]:
    system = ('你是检索子 Agent。根据任务写一条英文检索词，并给出返回条数 k（1–3）。'
              '只输出 JSON {"query": string, "k": integer}。')
    user = f"任务：{task.get('instruction') or task.get('original_need') or task.get('query')}"
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def reader_messages(task: dict, papers: list[dict]) -> list[dict]:
    lines = [f"[{paper['doc_id']}] {paper.get('title', '')}" for paper in papers]
    system = ('你是阅读子 Agent。从候选里选一篇最能回答任务的论文。'
              '只输出 JSON {"doc_id": ...}，doc_id 必须是候选之一。')
    user = (f"任务：{task.get('instruction') or task.get('original_need') or ''}\n\n"
            f"候选论文：\n" + '\n'.join(lines))
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def analyst_messages(task: dict, doc: dict, quotes: list[dict]) -> list[dict]:
    evidence = '\n'.join(f"({index}) {quote.get('text', '')}" for index, quote in enumerate(quotes))
    system = ('你是分析子 Agent。只根据下面给出的原文句子，用 2–3 句中文回答问题，并选择最能支撑结论的句子编号。'
              '输出 JSON {"answer": string, "quote_index": integer}。')
    user = (f"任务：{task.get('instruction') or task.get('original_need') or ''}\n\n"
            f"论文：{doc.get('title', '')}\n\n原文句子：\n{evidence}")
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def planner_messages(task: dict) -> list[dict]:
    system = ('你是规划子 Agent。把任务拆成 2–3 个可以用已读论文回答的子问题，每个子问题一句话。'
              '只输出 JSON {"subquestions": [string, ...]}。')
    user = f"任务：{task.get('instruction') or task.get('original_need') or task.get('query')}"
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def verifier_messages(task: dict, answers: list[dict], quotes: list[dict]) -> list[dict]:
    evidence = '\n'.join(f"({index}) {quote.get('text', '')}" for index, quote in enumerate(quotes))
    lines = [f"子问题：{item['question']}\n回答：{item['answer']}\n引用句编号：{item['quote_index']}" for item in answers]
    system = ('你是校验子 Agent。逐条判断每个回答是否被它引用的原文句子支撑：'
              '必须为每个回答单独写一句，并以编号（1、2…）开头。只有全部被支撑才算通过。'
              '输出 JSON {"supported": boolean, "reason": string}。')
    user = ('任务：' + str(task.get('instruction') or '') + '\n\n' + '\n\n'.join(lines) +
            '\n\n原文句子：\n' + evidence)
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def revision_messages(question: str, previous: str, failures: list[str], quotes: list[dict]) -> list[dict]:
    evidence = '\n'.join(f"({index}) {quote.get('text', '')}" for index, quote in enumerate(quotes))
    system = ('你上次的回答没有通过硬性检查：' + ', '.join(failures) + '。'
              '现在只根据原文句子，用 2–3 句中文完整回答问题；不要只给编号，不要复读问题。'
              '输出 JSON {"answer": string, "quote_index": integer}。')
    user = f"子问题：{question}\n上一版回答：{previous}\n\n原文句子：\n{evidence}"
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def verifier_retry_messages(task: dict, answers: list[dict], quotes: list[dict], failures: list[str]) -> list[dict]:
    messages = verifier_messages(task, answers, quotes)
    messages[0]['content'] += (' 上次输出没有逐条覆盖这些问题：' + ', '.join(failures) +
                               '。这次必须为每个回答单独写一句，并以编号（1、2…）开头。')
    return messages
