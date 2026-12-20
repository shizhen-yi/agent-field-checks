#!/usr/bin/env python3
"""Assemble a self-contained viewer from the public cases and the two recorded runs."""
import base64
import hashlib
import json
import sys
from pathlib import Path

import score

HERE = Path(__file__).resolve().parent


def text(name):
    return (HERE / name).read_text(encoding='utf-8')


def payload():
    cases = score.load_cases()
    facts = score.load_csv(HERE / 'reference.csv', score.SHEET)
    data = {
        'cases': list(cases.values()),
        'answers': score.submission(HERE / 'answers.csv', cases),
        'pairs': score.load_csv(HERE / 'pairs.csv', ('left', 'right')),
        'facts': {row[0]: [row[2], *(int(v) if v else None for v in row[3:7])] for row in facts},
        'samples': {k: text('runs/' + k + '.csv') for k in ('direct', 'extracted')},
        'tasks': {k: text('rules.txt') + '\n' + text(f) + '\n' + text('cases.jsonl')
                  for k, f in [('direct', 'direct.txt'), ('extracted', 'extract.txt')]}
    }
    return data


def build():
    data = json.dumps(payload(), ensure_ascii=True, separators=(',', ':')).replace('<', r'\u003c')
    html = (text('page.in.html').replace('__GRADER__', text('grader.js'))
            .replace('__PANEL__', text('panel.js')).replace('__DATA__', data))
    if html.count('<script>') != 1 or html.count('</script>') != 1:
        raise ValueError('expected a single script')
    body = html.split('<script>')[1].split('</script>')[0]
    digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
    return html.replace('__HASH__', digest)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: python3 build.py NEW_FILE.html')
    with Path(sys.argv[1]).open('x', encoding='utf-8', newline='') as output:
        output.write(build())
