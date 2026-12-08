#!/usr/bin/env python3
"""Local web page for the question bank and question sets.

Usage: python3 question_ui.py [--port 8765] [--no-open]
Opens http://127.0.0.1:8765 to add and edit questions (Yes/No or graded choices, which answers
count, ask-only-if conditions) and to pick which questions each set asks. It edits
questions/bank.json and questions/sets/*.json directly; a change that would break any set is
refused and nothing is written. Only listens on this machine.
"""
import argparse
import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from question_sets import BANK, KINDS, SETS, SetError, load_bank, load_spec, question_errors, resolve_ids

PAGE = Path(__file__).with_name('question_ui.html')
SET_NAME = re.compile(r'^[a-z0-9][a-z0-9_-]{0,40}$')
QUESTION_ID = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,15}$')


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    temporary.replace(path)


def set_names():
    return sorted(p.stem for p in SETS.glob('*.json'))


def set_errors():
    bank = load_bank()
    errors = {}
    for name in set_names():
        try:
            resolve_ids(name, bank)
        except SetError as exc:
            errors[name] = str(exc)
    return errors


def guarded_write(path, value):
    """Write, then refuse (and restore the old file) if any set gains an error."""
    before = set_errors()
    old = path.read_text(encoding='utf-8') if path.exists() else None
    write_json(path, value)
    new = {k: v for k, v in set_errors().items() if before.get(k) != v}
    if new:
        if old is None:
            path.unlink()
        else:
            path.write_text(old, encoding='utf-8')
        raise SetError(' | '.join(new.values()))


def state():
    bank = load_bank()
    sets = {}
    for name in set_names():
        spec = load_spec(name)
        try:
            ids, error = resolve_ids(name, bank), ''
        except SetError as exc:
            ids, error = [], str(exc)
        sets[name] = {'description': spec.get('description', ''), 'extends': spec.get('extends'), 'ids': ids,
                      'error': error}
    return {'bank': list(bank.values()), 'sets': sets, 'kinds': list(KINDS)}


def save_question(body):
    q = {k: v for k, v in body['question'].items() if v not in (None, '', [], {})}
    q.setdefault('tag', '')
    q.setdefault('definition', '')
    if not QUESTION_ID.match(q.get('id', '')):
        raise SetError('ID must start with a letter and use only letters, digits and _ (max 16)')
    bank = load_bank()
    if body.get('is_new') and q['id'] in bank:
        raise SetError(f'{q["id"]} already exists')
    order = list(bank)
    bank[q['id']] = q
    errors = question_errors(q, bank)
    if errors:
        raise SetError('; '.join(errors))
    guarded_write(BANK, [bank[i] for i in order] + ([q] if q['id'] not in order else []))
    if body.get('add_to_set'):
        name = body['add_to_set']
        ids = resolve_ids(name, load_bank())
        if q['id'] not in ids:
            save_set({'name': name, 'ids': ids + [q['id']], 'description': load_spec(name).get('description', ''),
                      'extends': load_spec(name).get('extends')})


def delete_question(body):
    qid, bank = body['id'], load_bank()
    users = [name for name in set_names() if qid in resolve_ids(name, bank)]
    users += [f'question {q["id"]} (ask_if)' for q in bank.values() if qid in (q.get('ask_if') or {})]
    if users:
        raise SetError(f'{qid} is still used by: {", ".join(users)}. Remove it there first.')
    write_json(BANK, [q for q in bank.values() if q['id'] != qid])


def save_set(body):
    name, ids = body['name'], body['ids']
    if not SET_NAME.match(name):
        raise SetError('Set names use lowercase letters, digits, - and _')
    bank = load_bank()
    ids = [i for i in bank if i in set(ids)]  # bank order
    spec = {'description': body.get('description', '')}
    base = body.get('extends')
    if base and base != name:
        base_ids = resolve_ids(base, bank)
        spec.update(extends=base, remove=[i for i in base_ids if i not in ids],
                    add=[i for i in ids if i not in base_ids])
    else:
        spec['questions'] = ids
    guarded_write(SETS / f'{name}.json', spec)


def delete_set(body):
    name = body['name']
    children = [n for n in set_names() if n != name and load_spec(n).get('extends') == name]
    if children:
        raise SetError(f'Sets {", ".join(children)} extend "{name}"; change them first.')
    (SETS / f'{name}.json').unlink()


ACTIONS = {'/api/question': save_question, '/api/question/delete': delete_question,
           '/api/set': save_set, '/api/set/delete': delete_set}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, content_type='application/json'):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/':
            self.send(200, PAGE.read_bytes(), 'text/html; charset=utf-8')
        elif self.path == '/api/state':
            self.send(200, state())
        else:
            self.send(404, {'error': 'not found'})

    def do_POST(self):
        action = ACTIONS.get(self.path)
        if not action:
            return self.send(404, {'error': 'not found'})
        try:
            action(json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0))))
        except SetError as exc:
            return self.send(400, {'error': str(exc)})
        except (KeyError, ValueError, TypeError) as exc:
            return self.send(400, {'error': f'Bad request: {exc}'})
        self.send(200, state())

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-open', action='store_true', help='do not open a browser tab')
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    url = f'http://127.0.0.1:{args.port}'
    print(f'Question editor at {url} (Ctrl+C to stop)', flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
