#!/usr/bin/env python3
"""Render a fork-sync report JSON into its self-contained bilingual HTML page and refresh the archive index.

Validates the hand-written ``curated`` object first and exits non-zero with every problem it finds.
The page loads nothing from the network: styles, script, and data are inline.

Usage: render.py docs/fork-sync/<target>.json [--draft]
  --draft  render even when curated text is missing, for a preview before the agent fills it in
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True, check=True).stdout.strip())
TEMPLATE = Path(__file__).resolve().parent.parent / 'assets' / 'report-template.html'
INDEX_FILES = ['README.md', 'README.zh.md']
INDEX_SLUG = 'fork-sync-index'
CATEGORIES = {'A', 'B', 'C'}
DECISIONS = {'adopt', 'disable', 'pin-config', 'not-shipped', 'undecided'}
PRIVACY = {'none', 'metadata', 'content-cloud'}
SEVERITIES = {'ok', 'watch', 'action'}
STATUSES = {'proposed', 'merged', 'skipped'}
COMMIT_LIKE = re.compile(r'(?<![a-z0-9])(?=[\da-f]{0,39}[a-f])[\da-f]{7,40}(?![a-z0-9])', re.I)


def check_text(errors: list[str], where: str, value: Any, required: bool = True) -> None:
    if not isinstance(value, dict) or set(value) - {'en', 'zh'}:
        errors.append(f'{where}: expected {{"en": ..., "zh": ...}}')
        return
    for lang in ('en', 'zh'):
        text = value.get(lang, '')
        if not isinstance(text, str):
            errors.append(f'{where}.{lang}: expected a string')
        elif required and not text.strip():
            errors.append(f'{where}.{lang}: empty')
    if bool(value.get('en', '').strip()) != bool(value.get('zh', '').strip()):
        errors.append(f'{where}: English and Chinese must both be present or both be empty')


def validate(report: dict[str, Any], draft: bool) -> list[str]:
    errors: list[str] = []
    curated = report.get('curated') or {}
    for key in ('summary', 'recommendation'):
        check_text(errors, f'curated.{key}', curated.get(key), required=not draft)
    outcome = curated.get('outcome') or {}
    if outcome.get('status') not in STATUSES:
        errors.append(f'curated.outcome.status: one of {sorted(STATUSES)}')
    if outcome.get('pr') is not None and not isinstance(outcome.get('pr'), int):
        errors.append('curated.outcome.pr: a pull request number or null')
    check_text(errors, 'curated.outcome.notes', outcome.get('notes'), required=False)
    for n, finding in enumerate(curated.get('privacyFindings') or []):
        where = f'curated.privacyFindings[{n}]'
        if finding.get('severity') not in SEVERITIES:
            errors.append(f'{where}.severity: one of {sorted(SEVERITIES)}')
        check_text(errors, f'{where}.title', finding.get('title'))
        check_text(errors, f'{where}.detail', finding.get('detail'))
    items = curated.get('items') or []
    if not items and not draft:
        errors.append('curated.items: classify every new or changed feature into A, B, or C')
    seen: set[str] = set()
    for n, item in enumerate(items):
        where = f"curated.items[{n}] ({item.get('id', '?')})"
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', str(item.get('id', ''))):
            errors.append(f'{where}.id: lowercase kebab-case')
        if item.get('id') in seen:
            errors.append(f'{where}.id: duplicate')
        seen.add(item.get('id'))
        if item.get('category') not in CATEGORIES:
            errors.append(f'{where}.category: one of A, B, C')
        if item.get('decision') not in DECISIONS:
            errors.append(f'{where}.decision: one of {sorted(DECISIONS)}')
        if item.get('privacy') not in PRIVACY:
            errors.append(f'{where}.privacy: one of {sorted(PRIVACY)}')
        if item.get('category') == 'A' and item.get('decision') not in ('not-shipped', 'undecided'):
            errors.append(f'{where}: category A items are not shipped, so their decision is not-shipped')
        if item.get('decision') in ('disable', 'pin-config') and not item.get('config'):
            errors.append(f'{where}.config: a disable or pin-config decision names the fork config it adds')
        check_text(errors, f'{where}.title', item.get('title'))
        check_text(errors, f'{where}.detail', item.get('detail'))
    if not draft and any(i.get('decision') == 'undecided' for i in items) and outcome.get('status') == 'merged':
        errors.append('curated.items: a merged release has no undecided items')
    names = set(re.findall(r'"name":\s*"([^"]+)"', subprocess.run(
        ['git', 'grep', '-h', '"name":', report['upstream']['target'], '--', '*package.json'],
        cwd=ROOT, capture_output=True, text=True).stdout))
    for item in items:
        for package in item.get('packages') or []:
            if package not in names:
                errors.append(f"curated.items ({item.get('id')}): package {package} does not exist at {report['upstream']['target']}")
        for path in item.get('evidence') or []:
            if subprocess.run(['git', 'cat-file', '-e', f"{report['upstream']['target']}:{path}"], cwd=ROOT).returncode != 0:
                errors.append(f"curated.items ({item.get('id')}): evidence path {path} does not exist at {report['upstream']['target']}")
    commits = set(subprocess.run(['git', 'rev-list', '--all', '--abbrev=7', '--abbrev-commit'], cwd=ROOT,
                                 capture_output=True, text=True).stdout.split())
    text = json.dumps(report, ensure_ascii=False)
    for token in set(COMMIT_LIKE.findall(text)):
        if any(c.startswith(token.lower()) or token.lower().startswith(c) for c in commits):
            errors.append(f'report contains the commit identifier {token}; name tags or pull requests instead')
    return errors


def embed(report: dict[str, Any]) -> str:
    template = TEMPLATE.read_text()
    data = json.dumps(report, ensure_ascii=False, indent=1).replace('</', '<\\/').replace('<!--', '<\\!--')
    title = f"Upstream sync report · {report['upstream']['target']}"
    return template.replace('__TITLE__', html.escape(title)).replace('__REPORT_DATA__', data)


def index_rows(directory: Path) -> list[str]:
    reports = []
    for path in directory.glob('*.json'):
        report = json.loads(path.read_text())
        if report.get('schema') == 1:
            reports.append(report)
    reports.sort(key=lambda r: (r['upstream']['targetDate'], r['upstream']['target']), reverse=True)
    rows = ['| Upstream / 上游 | Fork tag | Released / 发布 | Status / 状态 | Report / 报告 |', '|---|---|---|---|---|']
    for r in reports:
        target, outcome = r['upstream']['target'], r['curated']['outcome']
        rows.append(f"| `{target}` | `{outcome.get('forkTag') or '-'}` | {r['upstream']['targetDate']} | {outcome['status']} | "
                    f"[HTML]({target}.html) · [JSON]({target}.json) |")
    return rows


def refresh_index(directory: Path) -> None:
    block = '\n'.join([f'<!-- BEGIN GENERATED {INDEX_SLUG} -->', *index_rows(directory), f'<!-- END GENERATED {INDEX_SLUG} -->'])
    pattern = re.compile(rf'<!-- BEGIN GENERATED {INDEX_SLUG} -->.*?<!-- END GENERATED {INDEX_SLUG} -->', re.S)
    for name in INDEX_FILES:
        path = directory / name
        if not path.exists():
            sys.exit(f'{path} is missing; the skill creates the README pair with the generated index region')
        text = path.read_text()
        if not pattern.search(text):
            sys.exit(f'{path} has no {INDEX_SLUG} generated region')
        path.write_text(pattern.sub(lambda _: block, text))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('report', type=Path)
    parser.add_argument('--draft', action='store_true')
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    errors = validate(report, args.draft)
    if errors:
        sys.exit('report is incomplete:\n  ' + '\n  '.join(errors))
    out = args.report.with_suffix('.html')
    out.write_text(embed(report))
    print(f'wrote {out}')
    if args.report.resolve().parent == (ROOT / 'docs' / 'fork-sync').resolve() and not args.draft:
        refresh_index(args.report.parent)
        print('refreshed the README index pair; re-record it with: pnpm run verify-translation-pairing --write docs/fork-sync/README.md')


if __name__ == '__main__':
    main()
