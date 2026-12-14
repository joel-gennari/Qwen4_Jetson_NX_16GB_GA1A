"""Local text-only scoring and private interop with IFEval and EvalPlus."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .data import SPLITS, SUITES, _select

# Only a complete final answer line may supply the value.
NUMBER = re.compile(r'####[ \t]+([+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?)')


def _number(text):
    lines = text.strip().splitlines()
    match = NUMBER.fullmatch(lines[-1].strip()) if lines else None
    if not match or sum(line.lstrip().startswith('####') for line in lines) != 1:
        return None
    return Decimal(match[1].replace(',', ''))


def _validate(items, answers):
    if set(items) != set(answers) or not all(isinstance(x, str) for x in answers.values()):
        raise ValueError('Expected one text response per selected ID')


def grade_gsm(data_dir, split, answers):
    items = _select(data_dir, 'gsm8k', split)
    _validate(items, answers)
    grades = {}
    for key, row in items.items():
        expected = _number(row['answer'])
        if expected is None:
            raise ValueError('Invalid pinned GSM8K reference')
        observed = _number(answers[key])
        grades[key] = 'parse' if observed is None else ('pass' if observed == expected else 'wrong')
    return grades


def _jsonl(rows):
    return ''.join(json.dumps(x) + '\n' for x in rows).encode()


def export(data_dir, suite, split, answers, destination):
    """Write a complete, private subset for an external scorer. Never execute solutions."""
    if suite == 'gsm8k':
        raise ValueError('Use grade_gsm for numeric answers')
    items = _select(data_dir, suite, split)
    _validate(items, answers)
    dest = Path(destination).resolve()
    checkout = Path(__file__).resolve().parents[2]
    if dest == checkout or checkout in dest.parents:
        raise ValueError('Grading files must stay outside this checkout')
    files = {'input.jsonl': _jsonl(items.values())}
    if suite == 'ifeval':
        files['responses.jsonl'] = _jsonl(
            dict(prompt=row['prompt'], response=answers[key]) for key, row in items.items())
    else:
        files['samples.jsonl'] = _jsonl(
            dict(task_id=key, solution=answers[key]) for key in items)
    if dest.exists():
        if not all((dest/name).is_file() and (dest/name).read_bytes() == raw
                   for name, raw in files.items()):
            raise FileExistsError('Conflicting scorer input. Use a fresh private directory.')
        return dest
    with TemporaryDirectory(dir=dest.parent) as tmp:
        for name, raw in files.items():
            (Path(tmp)/name).write_bytes(raw)
        Path(tmp).rename(dest)
    return dest


def _ifeval_results(items, answers, path):
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    if len(rows) != len(items):
        raise ValueError('Incomplete IFEval output')
    grades = {}
    # Google emits one result per input, in input order, without task IDs.
    for (key, item), result in zip(items.items(), rows):
        flags = result['follow_instruction_list']
        if (result['prompt'] != item['prompt'] or result['response'] != answers[key]
                or result['instruction_id_list'] != item['instruction_id_list']
                or len(flags) != len(item['instruction_id_list'])
                or not all(type(x) is bool for x in flags)
                or result['follow_all_instructions'] is not all(flags)):
            raise ValueError('Mismatched IFEval output')
        grades[key] = 'pass' if all(flags) else 'wrong'
    return grades


def _evalplus_results(items, answers, path):
    rows = json.loads(path.read_bytes())['eval']
    if set(rows) != set(items):
        raise ValueError('Unexpected EvalPlus task IDs')
    grades = {}
    for key in items:
        result, = rows[key]
        if (result['task_id'] != key or result['solution'] != answers[key]
                or not isinstance(result['base_status'], str)
                or not isinstance(result['plus_status'], str)):
            raise ValueError('Expected matching EvalPlus base and extended results')
        passed = result['base_status'] == result['plus_status'] == 'pass'
        grades[key] = 'pass' if passed else 'wrong'
    return grades


def collect(data_dir, suite, split, answers, results_file):
    """Check exact answers and identities before reading an external report."""
    if suite == 'gsm8k':
        raise ValueError('Use grade_gsm for numeric answers')
    items = _select(data_dir, suite, split)
    _validate(items, answers)
    reader = _ifeval_results if suite == 'ifeval' else _evalplus_results
    return reader(items, answers, Path(results_file))


def _answers(path):
    answers = {}
    for line in path.read_bytes().splitlines():
        row = json.loads(line)
        if row['id'] in answers:
            raise ValueError('Duplicate response ID')
        answers[row['id']] = row['answer']
    return answers


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data_dir', type=Path)
    parser.add_argument('suite', choices=SUITES)
    parser.add_argument('split', choices=SPLITS)
    parser.add_argument('answers', type=Path, help='Private JSONL with id and answer fields')
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--export', type=Path)
    options.add_argument('--collect', type=Path)
    args = parser.parse_args()
    responses = _answers(args.answers)
    if args.export:
        export(args.data_dir, args.suite, args.split, responses, args.export)
    elif args.collect:
        print(json.dumps(collect(args.data_dir, args.suite, args.split, responses, args.collect)))
    elif args.suite == 'gsm8k':
        print(json.dumps(grade_gsm(args.data_dir, args.split, responses)))
    else:
        parser.error('Choose --export or --collect for external scoring')
