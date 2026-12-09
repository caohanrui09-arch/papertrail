"""Shared blackboard for the multi-agent prototype: one task, explicit state, full trace."""
from dataclasses import dataclass, field


@dataclass
class Blackboard:
    task: dict
    query: str = ''
    papers: list = field(default_factory=list)
    read_doc: str | None = None
    abstract: str = ''
    quotes: list = field(default_factory=list)
    answer: str = ''
    quote_index: int | None = None
    events: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def record(self, role: str, action: str, payload: dict, ok: bool = True, error: str | None = None) -> None:
        self.events.append({'role': role, 'action': action, 'payload': payload,
                            'ok': ok, 'error': error})

    def fail(self, role: str, action: str, error: str) -> None:
        self.errors.append({'role': role, 'action': action, 'error': error})
        self.record(role, action, {}, ok=False, error=error)

    def snapshot(self) -> dict:
        return {'query': self.query, 'papers': [p.get('doc_id') for p in self.papers],
                'read_doc': self.read_doc, 'quotes': len(self.quotes),
                'answer': self.answer, 'quote_index': self.quote_index,
                'errors': self.errors, 'events': len(self.events)}
