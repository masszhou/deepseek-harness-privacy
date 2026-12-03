#!/usr/bin/env python3
"""Collect the mechanical facts of one upstream release for the privacy fork's sync report.

Writes or refreshes ``docs/fork-sync/<target>.json``. The ``facts`` object is recomputed on
every run; the ``curated`` object, which the agent writes by hand, is preserved. The output never
contains commit identifiers: the repository reference check rejects them in maintained files.

Usage: collect.py [--target TAG] [--base TAG] [--fork-ref REF] [--out PATH]
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True, check=True).stdout.strip())
UPSTREAM_REPO = 'deepseek-ai/deepseek-harness'
TAG_GLOB = 'refs/tags/dsh-v*'
CATALOG_PATH = 'packages/util/official-bundles/src/bundles.ts'
INSTALLATION_PACKAGE = 'apps/cli/package.json'
SRC_PATHSPECS = ['packages/**/src/**', 'vendor/**/src/**']
TEST_PATH = re.compile(r'(^|/)(tests?|__tests__|fixtures)/|\.(spec|test|e2e)\.[cm]?[jt]sx?$')
# Registration calls that add fields, headers, or telemetry to outbound requests; see PRIVACY-FORK.md.
OUTBOUND_PATTERNS = [
    'deepseekLlmApiExtensions.register(',
    'deepseekLlmApiExtensions.registerHeader(',
    'otel.create',
]
NETWORK_CALL = re.compile(r'\bfetch\(|new WebSocket\(|\bhttps?\.request\(|\bhttps?\.get\(|from [\'"]undici[\'"]')
URL_HOST = re.compile(r'\b(?:https?|wss?)://([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})')
IGNORED_HOSTS = re.compile(r'(^|\.)(localhost|example\.(com|org|net)|w3\.org|json-schema\.org|schemas\.[a-z.]+|test|invalid)$')
SUBJECT = re.compile(r'^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?(?P<breaking>!)?:')


def git(*args: str, check: bool = True) -> str:
    """Run git in the repository root and return stdout."""
    result = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True)
    if check and result.returncode != 0:
        sys.exit(f'git {" ".join(args)} failed: {result.stderr.strip()}')
    return result.stdout


def show(rev: str, path: str) -> str | None:
    """Return a file's text at a revision, or None when it does not exist there."""
    result = subprocess.run(['git', 'show', f'{rev}:{path}'], cwd=ROOT, capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def release_tags(merged: str | None = None) -> list[str]:
    """Upstream release tags, newest first, optionally only those merged into a revision."""
    args = ['for-each-ref', '--sort=-creatordate', '--format=%(refname:short)']
    if merged:
        args.append(f'--merged={merged}')
    return [t for t in git(*args, TAG_GLOB).split() if '-privacy.' not in t]


def fork_repo() -> str:
    """The fork's GitHub owner/name, read from the origin remote."""
    url = git('remote', 'get-url', 'origin').strip()
    match = re.search(r'github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$', url)
    return match.group(1) if match else ''


def tag_date(tag: str) -> str:
    return git('log', '-1', '--format=%cs', tag).strip()


# ---------------------------------------------------------------------------
# Workspace packages


def workspace_packages(rev: str) -> dict[str, dict[str, Any]]:
    """Map every workspace package name at a revision to its directory and manifest."""
    paths = [p for p in git('ls-tree', '-r', '--name-only', rev).splitlines()
             if p.endswith('package.json') and not TEST_PATH.search(p) and '/examples/' not in p]
    batch = subprocess.run(['git', 'cat-file', '--batch'], cwd=ROOT, input=''.join(f'{rev}:{p}\n' for p in paths),
                           capture_output=True, text=True, check=True).stdout
    packages: dict[str, dict[str, Any]] = {}
    cursor = 0
    for path in paths:
        header_end = batch.index('\n', cursor)
        header = batch[cursor:header_end].split()
        if header[-1] == 'missing':
            cursor = header_end + 1
            continue
        size = int(header[2])
        body = batch[header_end + 1:header_end + 1 + size]
        cursor = header_end + 1 + size + 1
        try:
            manifest = json.loads(body)
        except json.JSONDecodeError:  # A malformed fixture manifest is not a workspace package.
            continue
        name = manifest.get('name')
        if isinstance(name, str) and name.startswith('@deepseek-ai/'):
            packages[name] = {'dir': str(Path(path).parent), 'manifest': manifest}
    return packages


def dependency_closure(packages: dict[str, dict[str, Any]], roots: list[str]) -> set[str]:
    """Workspace packages reachable from the given manifests' runtime dependencies."""
    seen: set[str] = set()
    stack = list(roots)
    while stack:
        name = stack.pop()
        if name in seen or name not in packages:
            continue
        seen.add(name)
        manifest = packages[name]['manifest']
        for section in ('dependencies', 'optionalDependencies', 'peerDependencies'):
            stack.extend(manifest.get(section, {}) or {})
    return seen


def package_of(row_name: str) -> str:
    """Strip a subpath export from a row's plugin name."""
    parts = row_name.split('/')
    return '/'.join(parts[:2]) if row_name.startswith('@') else parts[0]


# ---------------------------------------------------------------------------
# Official bundle catalog


def catalog(rev: str) -> dict[str, Any]:
    """Parse the bundle lists the installation selects, offers, installs on demand, or retires."""
    text = show(rev, CATALOG_PATH) or ''
    lists: dict[str, list[str]] = {}
    for match in re.finditer(r'export const (\w+)[^=]*=\s*(?:new Set\()?\[(.*?)\]', text, re.S):
        if match.group(1) != 'PROFILE_TEMPLATES':
            lists[match.group(1)] = re.findall(r"'([^']+)'", match.group(2))
    templates: dict[str, list[str]] = {}
    block = re.search(r'PROFILE_TEMPLATES[^=]*=\s*\{(.*?)\n\}', text, re.S)
    if block:
        for profile, bundles in re.findall(r"'?([\w-]+)'?:\s*\{\s*bundles:\s*\[(.*?)\]", block.group(1), re.S):
            templates[profile] = re.findall(r"'([^']+)'", bundles)
    return {'profiles': templates, 'lists': lists}


# ---------------------------------------------------------------------------
# Bundle rows


def _items(lines: list[str]) -> list[dict[str, Any]]:
    """Scan YAML list items into id paths with name and disabled keys; tolerant of `!!js` values."""
    items: list[dict[str, Any]] = []
    stack: list[tuple[int, dict[str, Any]]] = []
    for line in lines:
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        indent = len(line) - len(line.lstrip(' '))
        while stack and indent <= stack[-1][0]:
            stack.pop()
        dash = re.match(r'^(\s*)- (\w[\w-]*):\s*(.*)$', line)
        if dash:
            item = {'indent': indent, 'keys': {dash.group(2): dash.group(3).strip()}, 'parent': stack[-1][1] if stack else None}
            items.append(item)
            stack.append((indent, item))
            continue
        key = re.match(r'^\s*(\w[\w-]*):\s*(.*)$', line)
        if stack and key and indent == stack[-1][0] + 2:
            stack[-1][1]['keys'].setdefault(key.group(1), key.group(2).strip())
    return items


def _row_path(item: dict[str, Any]) -> str | None:
    ids: list[str] = []
    node: dict[str, Any] | None = item
    while node is not None:
        if 'id' in node['keys']:
            ids.append(node['keys']['id'])
        node = node['parent']
    return '/'.join(reversed(ids)) if 'id' in item['keys'] else None


def profile_rows(rev: str, packages: dict[str, dict[str, Any]], bundles: list[str]) -> dict[str, dict[str, str]]:
    """Compose a profile's rows from its bundle patch files in order: id path -> {package, disabled}."""
    rows: dict[str, dict[str, str]] = {}
    for bundle in bundles:
        entry = packages.get(bundle)
        if entry is None:
            continue
        patch = ((entry['manifest'].get('dsh') or {}).get('bundle') or {}).get('patch') or []
        for relative in [patch] if isinstance(patch, str) else patch:
            text = show(rev, str(Path(entry['dir']) / relative).replace('./', '')) or ''
            for item in _items(text.splitlines()):
                path = _row_path(item)
                if path is None:
                    continue
                keys = item['keys']
                row = rows.setdefault(path, {'package': '', 'disabled': 'false'})
                if keys.get('name'):
                    row['package'] = package_of(keys['name'].strip('\'"'))
                if 'disabled' in keys:
                    value = keys['disabled'].split('#')[0].strip()
                    row['disabled'] = 'true' if value == 'true' else 'false' if value == 'false' else f'when {value}'
    return {path: row for path, row in rows.items() if row['package']}


def row_changes(base: dict[str, dict[str, str]], target: dict[str, dict[str, str]]) -> list[dict[str, str]]:
    changes = []
    for path in sorted(set(base) | set(target)):
        before, after = base.get(path), target.get(path)
        if before == after:
            continue
        kind = 'added' if before is None else 'removed' if after is None else 'changed'
        changes.append({'row': path, 'change': kind,
                        'before': '' if before is None else f"{before['package']} disabled={before['disabled']}",
                        'after': '' if after is None else f"{after['package']} disabled={after['disabled']}"})
    return changes


# ---------------------------------------------------------------------------
# Outbound request audit


def files_matching(rev: str, pattern: str) -> set[str]:
    out = git('grep', '-l', '-F', pattern, rev, '--', *SRC_PATHSPECS, check=False)
    return {line.split(':', 1)[1] for line in out.splitlines() if not TEST_PATH.search(line)}


def added_source_lines(base: str, target: str) -> list[tuple[str, str]]:
    """(file, line) for every added line in non-test source files."""
    diff = git('diff', '-U0', '--no-color', base, target, '--', *SRC_PATHSPECS)
    current = ''
    lines = []
    for line in diff.splitlines():
        if line.startswith('+++ '):
            current = line[6:] if line.startswith('+++ b/') else ''
        elif line.startswith('+') and current and not TEST_PATH.search(current):
            lines.append((current, line[1:]))
    return lines


def outbound(base: str, target: str) -> dict[str, Any]:
    registrations = []
    for pattern in OUTBOUND_PATTERNS:
        before, after = files_matching(base, pattern), files_matching(target, pattern)
        registrations.append({'pattern': pattern, 'added': sorted(after - before), 'removed': sorted(before - after), 'total': len(after)})
    hosts: dict[str, set[str]] = {}
    calls: dict[str, int] = {}
    for file, line in added_source_lines(base, target):
        stripped = line.strip()
        if stripped.startswith(('//', '*', '/*')):
            continue
        for host in URL_HOST.findall(line):
            if not IGNORED_HOSTS.search(host.lower()):
                hosts.setdefault(host.lower(), set()).add(file)
        if NETWORK_CALL.search(line):
            calls[file] = calls.get(file, 0) + 1
    return {
        'registrations': registrations,
        'hosts': [{'host': h, 'files': sorted(f)} for h, f in sorted(hosts.items())],
        'networkCalls': [{'file': f, 'lines': n, 'side': 'client' if '/client/' in f else 'host'} for f, n in sorted(calls.items())],
    }


# ---------------------------------------------------------------------------
# Commits, guides, merge check


def commit_facts(base: str, target: str) -> dict[str, Any]:
    subjects = git('log', '--no-merges', '--format=%s', f'{base}..{target}').splitlines()
    scopes: dict[str, int] = {}
    breaking, features = [], []
    for subject in subjects:
        match = SUBJECT.match(subject)
        key = f"{match.group('type')}({match.group('scope') or '-'})" if match else 'other'
        scopes[key] = scopes.get(key, 0) + 1
        if match and match.group('breaking'):
            breaking.append(subject)
        if match and match.group('type') == 'feat':
            features.append(subject)
    return {
        'total': int(git('rev-list', '--count', f'{base}..{target}').strip()),
        'nonMerge': len(subjects),
        'topScopes': [{'scope': k, 'count': v} for k, v in sorted(scopes.items(), key=lambda kv: -kv[1])[:25]],
        'breaking': breaking,
        'features': features,
    }


def diff_stats(base: str, target: str) -> dict[str, int]:
    text = git('diff', '--shortstat', base, target)
    numbers = {k: int(v) for v, k in re.findall(r'(\d+) (file|insertion|deletion)', text)}
    return {'files': numbers.get('file', 0), 'insertions': numbers.get('insertion', 0), 'deletions': numbers.get('deletion', 0)}


def description(rev: str, path: str) -> str:
    text = show(rev, path) or ''
    match = re.search(r'^description:\s*"?(.*?)"?\s*$', text, re.M)
    return match.group(1).replace('\\"', '"') if match else ''


def upgrade_guides(base: str, target: str) -> list[dict[str, str]]:
    guides = []
    for line in git('diff', '--name-status', base, target, '--', 'docs/upgrade-guide').splitlines():
        status, path = line.split('\t')[0], line.split('\t')[-1]
        if not path.endswith('/guide.md'):
            continue
        directory = str(Path(path).parent)
        guides.append({'path': directory, 'status': 'added' if status.startswith('A') else 'modified' if status.startswith('M') else status,
                       'en': description(target, path), 'zh': description(target, f'{directory}/guide.zh.md')})
    return guides


def merge_check(fork_ref: str, target: str, base: str) -> dict[str, Any]:
    result = subprocess.run(['git', 'merge-tree', '--write-tree', '--name-only', '--no-messages', fork_ref, target],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode not in (0, 1):
        sys.exit(f'git merge-tree failed: {result.stderr.strip()}')
    conflicts = [line for line in result.stdout.splitlines()[1:] if line.strip()]
    fork_files = set(git('diff', '--name-only', base, fork_ref).split())
    upstream_files = set(git('diff', '--name-only', base, target).split())
    marked = [line.split(':', 2)[1] + ':' + line.split(':', 2)[2].split(':', 1)[0]
              for line in git('grep', '-n', '# privacy fork', fork_ref, '--', 'packages/bundle', check=False).splitlines()]
    return {'clean': result.returncode == 0, 'conflicts': conflicts, 'bothChanged': sorted(fork_files & upstream_files),
            'forkMarkedLines': marked}


# ---------------------------------------------------------------------------
# New packages


def new_packages(base_pkgs: dict[str, dict[str, Any]], target_pkgs: dict[str, dict[str, Any]],
                 target_catalog: dict[str, Any], default_packages: set[str], shipped: set[str]) -> list[dict[str, str]]:
    lists = target_catalog['lists']
    bundle_parent: dict[str, str] = {}
    for name, entry in target_pkgs.items():
        if (entry['manifest'].get('dsh') or {}).get('bundle'):
            for dep in entry['manifest'].get('dependencies', {}) or {}:
                bundle_parent.setdefault(dep, name)
    out = []
    for name in sorted(set(target_pkgs) - set(base_pkgs)):
        owner = bundle_parent.get(name, name)
        if name in default_packages:
            hint = 'C'
        elif owner in lists.get('OPTIONAL_BUNDLES', []) or name in lists.get('OPTIONAL_BUNDLES', []):
            hint = 'B'
        elif owner in lists.get('ON_DEMAND_BUNDLES', []) or owner in lists.get('CONNECTOR_BUNDLES', []):
            hint = 'A (installed separately)'
        elif name in shipped:
            hint = 'shipped dependency'
        else:
            hint = 'A'
        out.append({'name': name, 'dir': target_pkgs[name]['dir'], 'bundle': owner if owner != name else '', 'hint': hint})
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--fork-ref', default='origin/master', help='fork revision the release merges into')
    parser.add_argument('--base', help='upstream tag the fork currently contains (default: newest merged release tag)')
    parser.add_argument('--target', help='upstream tag to report on (default: newest release tag)')
    parser.add_argument('--out', help='report JSON path (default: docs/fork-sync/<target>.json)')
    args = parser.parse_args()

    base = args.base or next(iter(release_tags(args.fork_ref)), None)
    target = args.target or next(iter(release_tags()), None)
    if base is None or target is None:
        sys.exit('no upstream release tags found; run: git fetch upstream --tags')
    if base == target:
        sys.exit(f'{args.fork_ref} already contains {target}')

    base_pkgs, target_pkgs = workspace_packages(base), workspace_packages(target)
    base_catalog, target_catalog = catalog(base), catalog(target)
    profiles = {}
    default_packages: set[str] = set()
    for profile, bundles in target_catalog['profiles'].items():
        target_rows = profile_rows(target, target_pkgs, bundles)
        base_rows = profile_rows(base, base_pkgs, base_catalog['profiles'].get(profile, bundles))
        default_packages |= {row['package'] for row in target_rows.values() if row['disabled'] != 'true'}
        profiles[profile] = row_changes(base_rows, target_rows)
    installation = json.loads(show(target, INSTALLATION_PACKAGE) or '{}')
    shipped = dependency_closure(target_pkgs, list(installation.get('dependencies', {}) or {}))

    catalog_changes = {}
    for name in sorted(set(base_catalog['lists']) | set(target_catalog['lists'])):
        before, after = base_catalog['lists'].get(name, []), target_catalog['lists'].get(name, [])
        if before != after:
            catalog_changes[name] = {'added': [b for b in after if b not in before], 'removed': [b for b in before if b not in after]}

    facts = {
        'stats': diff_stats(base, target),
        'commits': commit_facts(base, target),
        'merge': merge_check(args.fork_ref, target, base),
        'upgradeGuides': upgrade_guides(base, target),
        'catalog': {'changes': catalog_changes, 'optional': target_catalog['lists'].get('OPTIONAL_BUNDLES', []),
                    'onDemand': target_catalog['lists'].get('ON_DEMAND_BUNDLES', []) + target_catalog['lists'].get('CONNECTOR_BUNDLES', [])},
        'profileRows': profiles,
        'newPackages': new_packages(base_pkgs, target_pkgs, target_catalog, default_packages, shipped),
        'removedPackages': sorted(set(base_pkgs) - set(target_pkgs)),
        'outbound': outbound(base, target),
    }

    out = Path(args.out) if args.out else ROOT / 'docs' / 'fork-sync' / f'{target}.json'
    previous = json.loads(out.read_text()) if out.exists() else {}
    report = {
        'schema': 1,
        'upstream': {'repo': UPSTREAM_REPO, 'base': base, 'target': target, 'baseDate': tag_date(base), 'targetDate': tag_date(target)},
        'fork': {'repo': fork_repo(), 'ref': args.fork_ref},
        'collectedOn': datetime.date.today().isoformat(),
        'facts': facts,
        'curated': previous.get('curated') or {
            'summary': {'en': '', 'zh': ''},
            'recommendation': {'en': '', 'zh': ''},
            'outcome': {'status': 'proposed', 'forkTag': f'{target}-privacy.1', 'pr': None, 'notes': {'en': '', 'zh': ''}},
            'privacyFindings': [],
            'items': [],
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'wrote {out}: {base} -> {target}, {facts["commits"]["total"]} commits, '
          f'{len(facts["newPackages"])} new packages, merge {"clean" if facts["merge"]["clean"] else "CONFLICTS"}')


if __name__ == '__main__':
    main()
