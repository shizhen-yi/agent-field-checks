#!/usr/bin/env python3
"""Score a complete set of field labels or extracted facts. Python 3.9+, no network."""
import argparse
import csv
import io
import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ('bottles', 'each_ml', 'total_ml', 'multipack')
LABELS = ('ready', 'review', 'reject')
FACTS = ('kind', 'units', 'bottles_per_unit', 'each_ml', 'source_total_ml')
SHEET = ('sku', 'source', 'kind', 'packs', 'bottles_per_pack', 'ml_per_bottle',
         'source_total_ml', 'listed_bottles', 'listed_each_ml', 'listed_total_ml', 'multipack')


def load_csv(path, header):
    with Path(path).open('rb') as f:
        data = f.read(65537)
    if len(data) > 65536:
        raise ValueError('CSV exceeds 64 KiB')
    rows = csv.reader(io.StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
    if tuple(next(rows, [])) != header:
        raise ValueError('expected header ' + ','.join(header))
    result = []
    for line, row in enumerate(rows, 2):
        if len(row) != len(header):
            raise ValueError('wrong column count in record %d' % line)
        result.append(row)
    return result


def encode_csv(header, rows):
    output = io.StringIO(newline='')
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue()


def load_cases():
    cases = {}
    for line in (HERE / 'cases.jsonl').read_text(encoding='utf-8').splitlines():
        item = json.loads(line)
        key = item['id']
        if key in cases or set(item['draft']) != set(FIELDS):
            raise ValueError('invalid cases file')
        cases[key] = item
    if len(cases) != 32:
        raise ValueError('expected 32 cases')
    return cases


def submission(path, cases, facts=False):
    columns = FACTS if facts else FIELDS
    result = {}
    for line, (key, *values) in enumerate(load_csv(path, ('id',) + columns), 2):
        if key not in cases or key in result:
            raise ValueError('unknown or repeated ID in record %d' % line)
        if facts:
            if values[0] not in ('uniform', 'mixed'):
                raise ValueError('expected uniform or mixed in record %d' % line)
            for i, v in enumerate(values[1:]):
                if not v:
                    values[i + 1] = None
                    continue
                if not v.isascii() or not v.isdecimal() or v.startswith('0') or len(v) > (15 if i == 3 else 5):
                    raise ValueError('invalid quantity in record %d' % line)
                values[i + 1] = int(v)
        elif not all(v in LABELS for v in values):
            raise ValueError('unknown or empty label in record %d' % line)
        result[key] = tuple(values)
    if result.keys() != cases.keys():
        raise ValueError('missing predictions for %d IDs' % (len(cases) - len(result)))
    return result


def worksheet(cases, facts):
    return [dict(zip(SHEET, (key, key, *facts[key], *(case['draft'][k] for k in FIELDS))))
            for key, case in cases.items()]


def checked(rows):
    # The kit ships the exact Claim Match checker next to this file.
    checker = HERE / 'multipack.py'
    if HERE.name == 'packaging' and HERE.parent.name == 'eval':
        checker = HERE.parents[1] / 'skills' / 'claim-match' / 'scripts' / 'multipack.py'
    if not checker.is_file():
        raise ValueError('use the complete offline kit or the project checkout for --facts')
    report = runpy.run_path(str(checker))['check'](rows)
    return {row['sku']: tuple(x['decision'] for x in row['checks']) for row in report['rows']}


def decision(labels):
    return max(labels, key=LABELS.index)


def compare(predictions, cases):
    truth = submission(HERE / 'answers.csv', cases)
    pairs = load_csv(HERE / 'pairs.csv', ('left', 'right'))
    if sorted(key for pair in pairs for key in pair) != sorted(cases):
        raise ValueError('every ID must belong to exactly one pair')
    changes = {}
    unsafe = []
    row_matches = 0
    per_field = dict.fromkeys(FIELDS, 0)
    for key in cases:
        gold, got = truth[key], predictions[key]
        for name, required, predicted in zip(FIELDS, gold, got):
            if required == predicted:
                per_field[name] += 1
            else:
                changes.setdefault(key, {})[name] = dict(expected=required, predicted=predicted)
        if decision(got) == decision(gold):
            row_matches += 1
        elif decision(got) == 'ready':
            unsafe.append(key)
    exact_pairs = sum(a not in changes and b not in changes for a, b in pairs)
    return dict(exact_pairs=exact_pairs, pairs=len(pairs), exact_rows=len(cases) - len(changes),
                rows=len(cases), field_matches=sum(per_field.values()), fields=len(cases) * len(FIELDS),
                per_field=per_field, row_decisions=row_matches, unsafe_approvals=unsafe, errors=changes)


def compare_sources(rows):
    """Check extracted facts separately. A withheld decision can mask lost evidence."""
    reference = load_csv(HERE / 'reference.csv', SHEET)
    targets = {line[0]: line[2:7] for line in reference}
    if len(targets) != len(reference) or set(targets) != {r['sku'] for r in rows}:
        raise ValueError('invalid reference IDs')
    known = 0
    errors = {}
    for row in rows:
        key = row['sku']
        for field, column, target in zip(FACTS, SHEET[2:7], targets[key]):
            actual = row[column]
            expected = target if field == 'kind' else int(target) if target else None
            if expected is not None:
                known += 1
            if actual != expected:
                errors.setdefault(key, {})[field] = dict(expected=expected, predicted=actual)
    cells = len(rows) * len(FACTS)
    return dict(exact_rows=len(rows) - len(errors), cells=cells, known_cells=known,
                matches=cells - sum(map(len, errors.values())), errors=errors)


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='one CSV row for every case')
    parser.add_argument('--facts', action='store_true', help='apply Claim Match to extracted facts')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--worksheet', action='store_true', help='print a worksheet for the browser exercise')
    output.add_argument('--labels', action='store_true', help='print the derived predictions')
    options = parser.parse_args(args)
    if (options.worksheet or options.labels) and not options.facts:
        parser.error('use --facts for this output')
    try:
        cases = load_cases()
        pred = submission(options.file, cases, options.facts)
        if options.facts:
            rows = worksheet(cases, pred)
            if options.worksheet:
                print(encode_csv(SHEET, (list(x.values()) for x in rows)), end='')
                return 0
            pred = checked(rows)
            if options.labels:
                print(encode_csv(('id',) + FIELDS, ([k, *pred[k]] for k in cases)), end='')
                return 0
        result = compare(pred, cases)
        if options.facts:
            result['sources'] = compare_sources(rows)
    except (OSError, UnicodeError, csv.Error, ValueError, KeyError, TypeError) as exc:
        message = str(exc) if type(exc) is ValueError else 'check paths, UTF-8 and the original file set'
        print('Invalid input. ' + message, file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(bool(result['errors'] or result.get('sources', {}).get('errors')))


if __name__ == '__main__':
    sys.exit(main())
