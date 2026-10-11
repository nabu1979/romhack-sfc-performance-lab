#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Offline navigation check. Does not validate historical manifests or run games."""
import argparse
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

REPO = 'nabu1979/romhack-sfc-performance-lab'
REQUIRED = ['README.md', 'ROADMAP.md', 'docs/CURRENT_STATUS.md', 'docs/USAGE.md',
            'docs/REPOSITORY_GUIDE.md', 'docs/SA1_APPLICABILITY_MATRIX.md',
            'docs/history/README.md', 'experiments/README.md', 'results/README.md',
            'experiments/sa1-profile-runtime/README.md']
SKIP_DIRS = {'.git', '__pycache__', '.venv', 'private', 'build'}
FORBIDDEN_SUFFIXES = {'.sfc', '.smc', '.rom', '.srm', '.sav', '.state', '.wram',
                      '.iram', '.bwram', '.o', '.exe', '.class'}
INLINE_LINK = re.compile(r'!?\[[^\]\n]*\]\((<[^>]+>|[^\s)]+)(?:\s+[^)]*)?\)')


def without_fences(text):
    out, fence = [], None
    for line in text.splitlines():
        match = re.match(r'^\s{0,3}(`{3,}|~{3,})', line)
        if match:
            token = match[1]
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            out.append('')
        else:
            out.append(line if fence is None else '')
    return '\n'.join(out)


def slug(text):
    text = re.sub(r'\[([^]]+)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'<[^>]*>', '', text).strip().lower()
    return ''.join(c for c in text if c in ' -_' or
                   unicodedata.category(c)[0] in 'LNM').replace(' ', '-')


def anchors(text):
    ids, counts = set(), {}
    for line in without_fences(text).splitlines():
        m = re.match(r'^\s{0,3}#{1,6}\s+(.+?)\s*#*$', line)
        if m:
            key = slug(m[1]); n = counts.get(key, 0); counts[key] = n + 1
            ids.add(key + ('-' + str(n) if n else ''))
    # Explicit HTML anchors are supported without fetching/rendering Markdown.
    ids.update(re.findall(r'<a\s+(?:[^>]*?\s)?(?:id|name)=["\']([^"\']+)', text))
    return ids


def local_target(root, source, target):
    parsed = urlsplit(target.strip('<>'))
    if parsed.scheme or parsed.netloc:
        prefix = '/' + REPO + '/'
        if parsed.netloc == 'github.com' and parsed.path.startswith(prefix):
            rest = parsed.path[len(prefix):].split('/', 2)
            if len(rest) >= 2 and rest[0] in {'blob', 'tree'} and rest[1] == 'main':
                return root / unquote(rest[2] if len(rest) > 2 else ''), unquote(parsed.fragment)
        return None
    path = unquote(parsed.path)
    return ((root / path.lstrip('/')) if path.startswith('/') else
            (source.parent / path if path else source)), unquote(parsed.fragment)


def check(root, required=REQUIRED):
    root = Path(root).resolve()
    errors, count, anchor_count, docs = [], 0, 0, 0
    files = [p for p in root.rglob('*') if p.is_file() and
             not any(part in SKIP_DIRS for part in p.relative_to(root).parts)]
    for name in required:
        if not (root / name).is_file(): errors.append({'file': name, 'error': 'missing required entry'})
    for p in sorted(files):
        rel = str(p.relative_to(root))
        if p.suffix.lower() in FORBIDDEN_SUFFIXES:
            errors.append({'file': rel, 'error': 'private/binary artifact suffix'})
        if p.suffix.lower() != '.md': continue
        docs += 1
        text = without_fences(p.read_text(encoding='utf-8'))
        for m in INLINE_LINK.finditer(text):
            target = m[1]; resolved = local_target(root, p, target)
            if resolved is None: continue
            count += 1; q, fragment = resolved; q = q.resolve()
            problem = None
            if not q.is_relative_to(root): problem = 'link escapes repository'
            elif not q.exists(): problem = 'missing target'
            elif fragment and q.is_file() and q.suffix.lower() == '.md':
                anchor_count += 1
                if fragment not in anchors(q.read_text(encoding='utf-8')): problem = 'missing heading/anchor'
            if problem:
                errors.append({'file': rel, 'line': text[:m.start()].count('\n') + 1,
                               'target': target, 'error': problem})
    return {'passed': not errors, 'markdown_files': docs, 'local_links_checked': count,
            'anchors_checked': anchor_count, 'errors': errors,
            'scope': 'inline Markdown local/main links, ATX headings, required entries, artifact suffixes; no external network, emulator or historical-manifest verification',
            'excluded_local_directory_names': sorted(SKIP_DIRS)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(); result = check(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
