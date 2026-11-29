"""Project the working sources into a standalone release tree with safe metadata."""

import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from build_release_evidence import ROOT, VERSION, encoded, sanitized


DOCUMENTS = ('README.md', 'SCIENTIFIC_REPORT.md', 'THEORY_GUIDE.md', 'REPRODUCIBILITY.md',
             'AI_AUTONOMY_REPORT.md', 'FUTURE_WORK.md', 'NOTICE.md', 'CITATION.cff', 'BIBLIOGRAPHY.md',
             'RESEARCH_ROADMAP.md', 'RESEARCH_SPEC.md', 'MECHANISTIC_PROTOCOL.md', 'EXPERIMENT_PROTOCOL.md',
             'requirements.txt', 'AUTONOMY_METRICS.csv')
INTERNAL = ('AGENTS.md', 'PLAN.md', 'AI_LOG.md', 'DECISIONS.md')
PRIVATE = re.compile(rb'/Users/[A-Za-z0-9_-]+/|/home/[A-Za-z0-9_-]+/|/private/var/|/var/folders/|'
                     rb'\.home-life\.|[\w.+-]{1,64}@[\w.-]{1,128}\.[a-z]{2,}|Neuro-X|Professor Veronese|EPFL|'
                     rb'[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}', re.I)
SOURCE_PATHS = re.compile(rb'/Users/[A-Za-z0-9_-]+/|/home/[A-Za-z0-9_-]+/|/var/folders/[a-z0-9]+/|'
                          rb'\.home-life\.|[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}', re.I)
GITHUB_NOREPLY = re.compile(r'[1-9][0-9]*\+[a-zA-Z0-9-]+@users\.noreply\.github\.com')


def publication_identity():
    identity = {
        field: subprocess.run(['git', '-C', str(ROOT), 'config', '--local', '--get', f'user.{field}'],
                              capture_output=True, text=True).stdout.strip()
        for field in ('name', 'email')
    }
    if not identity['name'] or '\n' in identity['name'] or not GITHUB_NOREPLY.fullmatch(identity['email']):
        raise ValueError('Set repository-local Git user.name and the publisher’s ID-based GitHub noreply user.email')
    return identity['name'], identity['email']


def scrub_structured(name, raw):
    if name.endswith('.json'):
        original = json.loads(raw)
        data = sanitized(original)
        return raw if original == data else encoded(data)
    elif name.endswith(('.jsonl', '.jsonl.gz')):
        payload = gzip.decompress(raw) if name.endswith('.gz') else raw
        if PRIVATE.search(payload):
            data = b''.join(json.dumps(sanitized(json.loads(line)), sort_keys=True).encode() + b'\n'
                            for line in payload.splitlines() if line.strip())
            return gzip.compress(data, compresslevel=1, mtime=0) if name.endswith('.gz') else data
    return raw


def public_copy(name, raw):
    if name == 'RESEARCH_ROADMAP.md':
        raw = re.sub(rb'The research should fit around the supervisor.s Biomedical Engineering degree,.*?\n\n',
                     b'The supervisor balances this research with other academic commitments.\n\n', raw, flags=re.S)
    if name.endswith('.md') and name not in ('MECHANISTIC_PROTOCOL.md', 'reports/PHASE_04B_FROZEN_PROTOCOL.md'):
        for private in INTERNAL:
            raw = raw.replace(f']({private})'.encode(), b'](AI_AUTONOMY_REPORT.md)')
            raw = raw.replace(f'](../{private})'.encode(), b'](../AI_AUTONOMY_REPORT.md)')
    if name.startswith('reports/'):
        raw = scrub_structured(name, raw)
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--release-version', default=VERSION)
    args = parser.parse_args()
    try:
        publisher_name, publisher_email = publication_identity()
    except ValueError as exc:
        parser.error(str(exc))

    assets = args.assets.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = [ROOT / p for p in DOCUMENTS]
    paths.extend(path for name in ('LICENSE', 'LICENSE-CONTENT.md', '.gitattributes')
                 if (path := ROOT / name).is_file())
    paths.extend(path for name in ('VERIFICATION.json', 'SOURCE_SHA256SUMS')
                 if (path := ROOT / 'release' / name).is_file())
    for directory, patterns in (('sqsn', ('*.py',)), ('scripts', ('*.py',)), ('tests', ('test_*.py',)),
                                ('reports', ('*.md', '*.json', '*.jsonl', '*.gz', '*.csv', '*.txt', 'figures/*.svg'))):
        paths.extend(p for pattern in patterns for p in (ROOT / directory).glob(pattern))
    manuscript_inventory = ROOT / 'release' / 'MANUSCRIPT.json'
    if manuscript_inventory.is_file():
        paths.append(manuscript_inventory)
        for entry in json.loads(manuscript_inventory.read_text())['files']:
            relative = Path(entry['path'])
            if relative.parts[:1] != ('paper',) or '..' in relative.parts:
                raise ValueError(f'invalid manuscript inventory path: {relative}')
            path = ROOT / relative
            if sha256(path.read_bytes()).hexdigest() != entry['sha256']:
                raise ValueError(f'manuscript file differs from its inventory: {relative}')
            paths.append(path)
    redactions = {}
    for path in sorted(paths):
        name = path.relative_to(ROOT).as_posix()
        before = path.read_bytes()
        after = public_copy(name, before)
        uncompressed = gzip.decompress(after) if name.endswith('.gz') else after
        scan = SOURCE_PATHS if name.endswith(('.py', '.pdf')) else PRIVATE
        if match := scan.search(uncompressed):
            # Report the location, never the matched private content.
            raise ValueError(f'private value in {name} near byte {match.start()}')
        if before != after:
            redactions[name] = {'private_sha256': sha256(before).hexdigest(), 'public_sha256': sha256(after).hexdigest()}
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(after)
    (out / 'release').mkdir(exist_ok=True)
    for name in ('ASSETS.json', 'SHA256SUMS'):
        shutil.copyfile(assets / name, out / 'release' / name)
    origin = {'version': args.release_version, 'evidence_bundle_version': VERSION,
              'production_freeze': '49f7c57efa6dbd4604f9933f5b87d4a8181b37f5',
              'confirmation_complete': '4b4f21458b51c5ff5a5b582b2f3031dff0d2fae8',
              'final_ai_review': '1c8e7bc80d71', 'sanitized_copies': redactions}
    (out / 'release/PROVENANCE.json').write_bytes(encoded(origin))
    (out / '.gitignore').write_text('__pycache__/\n.venv/\nverification-*/\nassets/\nevidence-*/\n.DS_Store\n')
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(out)], check=True)
    git = ['git', '-C', str(out)]
    for key, value in (('user.name', publisher_name), ('user.email', publisher_email), ('user.useConfigOnly', 'true')):
        subprocess.run([*git, 'config', '--local', key, value], check=True)
    subprocess.run(['git', '-C', str(out), 'add', '--all'], check=True)
    commit_env = dict(os.environ, GIT_AUTHOR_NAME=publisher_name, GIT_AUTHOR_EMAIL=publisher_email,
                      GIT_COMMITTER_NAME=publisher_name, GIT_COMMITTER_EMAIL=publisher_email)
    subprocess.run([*git, 'commit', '-qm', f'Publish SQSN {args.release_version} research snapshot'],
                   check=True, env=commit_env)
    print(subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip())


if __name__ == '__main__':
    main()
