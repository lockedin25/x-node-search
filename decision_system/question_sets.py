#!/usr/bin/env python3
"""Question bank and named question sets for jev_screen.py and signals.py.

Usage:
    python3 question_sets.py list                 # every set, with counts by kind
    python3 question_sets.py show campus [--full] # every question a set will ask (+ added, - removed)
    python3 question_ui.py                        # web page to add/edit questions and build sets

Bank: questions/bank.json holds every question:
    id, kind, tag, question, definition       required; kind is hard | conditional | override | preference | info
    choices   {"label": "criterion", ...}     optional graded answer; default Yes / No (Unknown is always added)
    fires_on  ["label", ...]                  answers that count for the kind (eliminate / deprioritise /
                                              signal); default ["Yes"]. info questions never count.
    ask_if    {"QID": ["label", ...]}         only ask when every listed question was answered with one of
                                              those labels at high confidence; otherwise it is skipped
Stored answers are reused while the question text, definition and choices are unchanged (qhash);
editing any of them re-asks the question next run.
Sets: questions/sets/<name>.json, either
    {"description": "...", "questions": ["H1", "H2", ...]}                  explicit list, or
    {"description": "...", "extends": "default", "remove": [...], "add": [...]}  start from another set
A swap is a remove plus an add. A conditional question's prerequisites must be in the same set.
"""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent
BANK = HERE / 'questions' / 'bank.json'
SETS = HERE / 'questions' / 'sets'
KINDS = ('hard', 'conditional', 'override', 'preference', 'info')
YES_NO = {'Yes': 'The evidence supports Yes.', 'No': 'The evidence supports No.'}
UNKNOWN = 'The evidence cannot establish an answer.'


class SetError(Exception):
    pass


def load_bank():
    return {q['id']: q for q in json.loads(BANK.read_text(encoding='utf-8'))}


def load_spec(name):
    path = SETS / f'{name}.json'
    if not path.exists():
        raise SetError(f'No question set "{name}". Sets: {", ".join(sorted(p.stem for p in SETS.glob("*.json")))}')
    return json.loads(path.read_text(encoding='utf-8'))


def criteria(q):
    """Answer labels -> criterion text sent to Jev; Unknown is always available."""
    return {**(q.get('choices') or YES_NO), 'Unknown': UNKNOWN}


def fires_on(q):
    return [] if q['kind'] == 'info' else q.get('fires_on') or ['Yes']


def qhash(q):
    """Changes whenever the meaning of a question changes, so its stored answers are re-asked."""
    text = f'{q["question"]}\n{q["definition"]}'
    if q.get('choices'):
        text += '\n' + json.dumps(q['choices'], sort_keys=True)
    return hashlib.sha1(text.encode()).hexdigest()[:10]


def chosen_probability(row):
    if not row or not row.get('answer'):
        return 0.0
    value = row.get('answer_probability') or row.get(f'{row["answer"].lower()}_probability')
    return float(value or 0)


def confident(row, labels, high):
    return bool(row) and row.get('status') == 'completed' and row['answer'] in labels \
        and chosen_probability(row) >= high


def gate_open(q, answers, high):
    """True when every ask_if prerequisite has a confident answer in its allowed labels."""
    return all(confident(answers.get(pid), labels, high) for pid, labels in (q.get('ask_if') or {}).items())


def question_errors(q, bank):
    """Problems with one bank question (also used by the web UI before saving)."""
    errors = []
    if q.get('kind') not in KINDS:
        errors.append(f'{q.get("id")}: kind must be one of {", ".join(KINDS)}')
    if not str(q.get('question', '')).strip():
        errors.append(f'{q.get("id")}: question text is empty')
    labels = list(criteria(q))
    if q.get('choices') and len(q['choices']) < 2:
        errors.append(f'{q["id"]}: give at least two choices')
    if 'Unknown' in (q.get('choices') or {}):
        errors.append(f'{q["id"]}: Unknown is added automatically, remove it from choices')
    errors += [f'{q["id"]}: fires_on "{label}" is not one of its answers' for label in q.get('fires_on') or []
               if label not in labels]
    for pid, wanted in (q.get('ask_if') or {}).items():
        if pid == q['id'] or pid not in bank:
            errors.append(f'{q["id"]}: ask_if refers to unknown question {pid}')
            continue
        errors += [f'{q["id"]}: ask_if {pid} = "{label}" is not one of {pid}\'s answers'
                   for label in wanted if label not in criteria(bank[pid])]
    return errors


def resolve_ids(name, bank, chain=()):
    if name in chain:
        raise SetError(f'Question set loop: {" -> ".join(chain + (name,))}')
    spec = load_spec(name)
    ids = list(spec['questions']) if 'questions' in spec else resolve_ids(spec['extends'], bank, chain + (name,))
    remove, add = spec.get('remove', []), spec.get('add', [])
    errors = [f'removes {i}, which is not in the set' for i in remove if i not in ids]
    ids = [i for i in ids if i not in remove] + add
    errors += [f'{i} is not in questions/bank.json' for i in ids if i not in bank]
    errors += [f'{i} appears twice' for i in sorted({i for i in ids if ids.count(i) > 1})]
    for i in (i for i in ids if i in bank):
        errors += question_errors(bank[i], bank)
        errors += [f'{i} is conditional on {pid}, which is not in the set'
                   for pid in bank[i].get('ask_if') or {} if pid in bank and pid not in ids]
    errors += cycle_errors([bank[i] for i in ids if i in bank])
    if errors:
        raise SetError(f'Question set "{name}": ' + '; '.join(errors))
    return ids


def cycle_errors(questions):
    parents = {q['id']: list(q.get('ask_if') or {}) for q in questions}
    errors = []
    for start in parents:
        seen, stack = set(), list(parents[start])
        while stack:
            node = stack.pop()
            if node == start:
                errors.append(f'{start} is (indirectly) conditional on itself')
                break
            if node not in seen:
                seen.add(node)
                stack += parents.get(node, [])
    return errors


def load_set(name):
    """The questions a set will ask, as bank entries, in set order. Exits with a clear message on errors."""
    try:
        bank = load_bank()
        return [bank[i] for i in resolve_ids(name, bank)]
    except SetError as exc:
        raise SystemExit(str(exc))


def describe_answers(q):
    labels = [label for label in criteria(q) if label != 'Unknown']
    fire = fires_on(q)
    text = ' / '.join(f'[{label}]' if label in fire else label for label in labels)
    condition = '; '.join(f'only if {pid} = {" or ".join(labels)}' for pid, labels in (q.get('ask_if') or {}).items())
    return text + (f'   ({condition})' if condition else '')


def show(name, full=False):
    bank, spec = load_bank(), load_spec(name)
    questions = load_set(name)
    base = set(resolve_ids(spec['extends'], bank)) if 'extends' in spec else None
    lines = [f'Set "{name}": {len(questions)} questions. {spec.get("description", "")}',
             'Answers in [brackets] count for the kind (eliminate / deprioritise / signal).']
    if base is not None:
        lines.append(f'Extends "{spec["extends"]}": +{len(spec.get("add", []))} added, '
                     f'-{len(spec.get("remove", []))} removed')
    for kind in KINDS:
        group = [q for q in questions if q['kind'] == kind]
        if group:
            lines += ['', f'{kind} ({len(group)})']
        for q in group:
            mark = '+' if base is not None and q['id'] not in base else ' '
            lines.append(f'{mark} {q["id"]:<5} {q["question"]}')
            if q.get('choices') or q.get('ask_if') or q.get('fires_on') or q['kind'] == 'info':
                lines.append(f'        answers: {describe_answers(q)}')
            if full:
                lines.append(f'        {q["definition"]}')
    if spec.get('remove'):
        lines += ['', f'Removed from "{spec["extends"]}":' if base is not None else 'Removed:']
        lines += [f'- {i:<5} {bank[i]["question"]}' for i in spec['remove']]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list', help='list every set')
    show_cmd = sub.add_parser('show', help='show every question a set will ask')
    show_cmd.add_argument('name')
    show_cmd.add_argument('--full', action='store_true', help='include each definition')
    args = parser.parse_args()
    if args.command == 'show':
        try:
            print(show(args.name, args.full))
        except SetError as exc:
            raise SystemExit(str(exc))
        return
    for path in sorted(SETS.glob('*.json')):
        questions = load_set(path.stem)
        counts = ', '.join(f'{sum(q["kind"] == k for q in questions)} {k}' for k in KINDS)
        print(f'{path.stem:<16} {len(questions):>3} questions ({counts})\n{"":<16} {load_spec(path.stem).get("description", "")}')


if __name__ == '__main__':
    main()
