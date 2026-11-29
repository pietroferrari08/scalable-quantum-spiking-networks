"""Package the retained development and confirmation evidence without running cells."""

import argparse
from hashlib import file_digest, sha256
import gzip
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
VERSION = '1.0.0-rc.1'


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def encoded(data):
    return (json.dumps(data, indent=2, sort_keys=True) + '\n').encode()


def sanitized(value):
    if isinstance(value, dict):
        clean = [(sanitized(k), sanitized(v)) for k, v in value.items()
                 if k not in ('boot', 'host', 'hostname', 'numeric_runtime', 'controlled_access_root')]
        result = dict(clean)
        if len(result) != len(clean):
            raise ValueError('sanitized metadata keys collide')
        return result
    if isinstance(value, list):
        return [sanitized(v) for v in value]
    if isinstance(value, str) and '/scalable-quantum-spiking-networks/' in value:
        return value.split('/scalable-quantum-spiking-networks/', 1)[1]
    return value


def safe_text(payload, label):
    if re.search(rb'/Users/|/private/|/var/folders/|\.home-life\.|[\w.+-]+@[\w.-]+\.[a-z]{2,}', payload, re.I):
        raise ValueError(f'private metadata in {label}')


class Package:
    def __init__(self, tar, cohort):
        self.tar = tar
        self.manifest = {'version': VERSION, 'cohort': cohort, 'files': {}}

    def add(self, name, stream, length, checksum):
        if name in self.manifest['files']:
            raise ValueError(f'duplicate archive name: {name}')
        entry = tarfile.TarInfo(name)
        entry.size, entry.mode = length, 0o644
        self.tar.addfile(entry, stream)
        self.manifest['files'][name] = {'bytes': length, 'sha256': checksum}

    def file(self, path, name, expected=None):
        actual = digest(path)
        if expected is not None and actual != expected:
            raise ValueError(f'archived file differs: {name}')
        with path.open('rb') as stream:
            self.add(name, stream, path.stat().st_size, actual)

    def text(self, name, value):
        safe_text(value, name)
        self.add(name, BytesIO(value), len(value), sha256(value).hexdigest())

    def metadata(self, path, name):
        raw = path.read_bytes()
        if path.suffix == '.jsonl':
            value = b''.join(json.dumps(sanitized(json.loads(line)), sort_keys=True).encode()+b'\n'
                             for line in raw.splitlines())
        else:
            original = json.loads(raw)
            clean = sanitized(original)
            value = raw if original == clean else encoded(clean)
        self.text('metadata/' + name, value)
        self.manifest.setdefault('private_source_sha256', {})[name] = sha256(raw).hexdigest()

    def finalize(self):
        data = encoded(self.manifest)
        self.add('MANIFEST.json', BytesIO(data), len(data), sha256(data).hexdigest())


def confirmation(package, root):
    inventory = json.loads((REPORTS / 'PHASE_04B_ARCHIVES.json').read_text())
    if len(inventory) != 544:
        raise ValueError('confirmation roster must contain 544 cells')
    for row in inventory:
        name = row['path']
        package.file(root / name, name, row['packed_sha256'])
        marker = Path(name).with_name('result.json')
        payload = (root / marker).read_bytes()
        if sha256(payload).hexdigest() != row['result_sha256']:
            raise ValueError(f'invalid confirmation result marker: {marker}')
        package.text(marker.as_posix(), payload)
    for name in ('allocation.json', 'closure.json', 'events.jsonl'):
        package.metadata(root / name, name)
    package.metadata(REPORTS / 'PHASE_04B_INTERRUPTION.json', 'interruption.json')
    for name in ('REGISTRY', 'CUSTODY', 'AUTHORIZATION', 'FREEZE', 'PROVENANCE', 'INDEPENDENT_AUDIT'):
        package.metadata(REPORTS / f'PHASE_04B_{name}.json', name.lower()+'.json')
    for name in ('PHASE_04B_STATISTICS.json', 'PHASE_04B_DIAGNOSTICS.json', 'PHASE_03B_RESULTS.json'):
        package.text('figure-inputs/' + name, (REPORTS / name).read_bytes())


def development(package, root, scratch):
    provenance = json.loads((REPORTS / 'PHASE_03B_PROVENANCE.json').read_text())
    records = [r for r in provenance['inventory'] if r['identity']['purpose'] == 'science']
    if len(records) != 204:
        raise ValueError('development roster must contain 204 science cells')
    catalogue = {}
    for row in records:
        ident = row['identity']
        draw, width, family, mode = (ident[k] for k in ('draw', 'width', 'family', 'mode'))
        name = f'cells/{draw}/{width}-{family}-{mode}'
        original = root / row['local_path']
        marker = original.parent.parent / 'completed.json'
        package.text(name + '/result.json', marker.read_bytes())
        with tempfile.NamedTemporaryFile(dir=scratch) as spool, original.open('rb') as inp:
            hasher = sha256()
            with gzip.GzipFile(fileobj=spool, mode='wb', filename='', mtime=0, compresslevel=1) as packed:
                while block := inp.read(1024*1024):
                    hasher.update(block)
                    packed.write(block)
            if hasher.hexdigest() != row['sha256']:
                raise ValueError(f'development evidence differs: {name}')
            spool.flush()
            package.file(Path(spool.name), name + '/evidence.h5.gz')
        catalogue[f'{draw}/{width}/{family}/{mode}'] = {'raw_sha256': row['sha256'], 'raw_bytes': row['bytes']}
    package.text('metadata/inventory.json', encoded(catalogue))
    for name in ('allocation.json', 'closure.json', 'events.jsonl', 'registered_splits.json', 'resource_closure.json'):
        package.metadata(root / name, name)
    for name in ('PHASE_03B_RESULTS.json', 'PHASE_03B_CURVES.csv', 'PHASE_03B_POPULATION.csv'):
        package.text('figure-inputs/' + name, (REPORTS / name).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirmation', required=True, type=Path)
    parser.add_argument('--development', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    for cohort, source in (('confirmation', args.confirmation), ('development', args.development)):
        path = args.out / f'sqsn-{VERSION}-{cohort}.tar'
        with tarfile.open(path, 'w', format=tarfile.PAX_FORMAT) as bundle:
            package = Package(bundle, cohort)
            if cohort == 'confirmation':
                confirmation(package, source)
            else:
                development(package, source, args.out)
            package.finalize()
        rows.append({'name': path.name, 'bytes': path.stat().st_size, 'sha256': digest(path),
                     'files': len(package.manifest['files'])})
    (args.out / 'ASSETS.json').write_bytes(encoded(rows))
    (args.out / 'SHA256SUMS').write_text(''.join(f"{row['sha256']}  {row['name']}\n" for row in rows))
    print(json.dumps(rows))


if __name__ == '__main__':
    main()
