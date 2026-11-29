"""Reconstruct release results from published counts or verified cohort archives."""

import argparse
import gzip
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import tempfile

from phase04b_review_audit import check_inference, counts, digest, load, require
from release_figures import headline

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
THREADS = ('OPENBLAS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'OMP_NUM_THREADS',
           'MKL_NUM_THREADS', 'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS')


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def extract(asset, checksum, out):
    require(digest(asset) == checksum.lower(), 'download SHA-256 differs')
    with tarfile.open(asset, 'r:*') as bundle:
        seen = set()
        for member in bundle:
            path = PurePosixPath(member.name)
            require(member.isfile() and member.name not in seen and not path.is_absolute()
                    and '..' not in path.parts and '\\' not in member.name,
                    f'unexpected tar member {member.name}')
            seen.add(member.name)
            bundle.extract(member, out, filter='data')
    check_manifest(out)


def check_manifest(root):
    manifest = json.loads((root / 'MANIFEST.json').read_text())
    require(manifest['version'] == '1.0.0-rc.1', 'unexpected evidence schema version')
    paths = {x.relative_to(root).as_posix() for x in root.rglob('*') if x.is_file()}
    require(paths == {'MANIFEST.json', *manifest['files']}, 'incomplete or extra bundle payload')
    for name, info in manifest['files'].items():
        path = root / name
        require(not Path(name).is_absolute() and '..' not in Path(name).parts and not path.is_symlink()
                and path.stat().st_size == info['bytes'], f'bad payload path or size {name}')
        # Cell payloads are checked against both transport and scientific inventories during restoration.
        if not (name.startswith('cells/') and name.endswith('.h5.gz')):
            require(digest(path) == info['sha256'], f'manifest checksum differs for {name}')
    return manifest


def counts_only(out):
    stats = load(REPORTS, 'STATISTICS')
    proof = load(REPORTS, 'PROVENANCE')
    require(digest(REPORTS / 'PHASE_04B_COUNTS.csv.gz') == proof['descriptive_counts_sha256'], 'count file differs')
    keys = {tuple(x['key']) for x in load(REPORTS, 'ARCHIVES')}
    require(len(keys) == 544, 'scientific inventory size differs')
    ordinary, swaps, count_rows = counts(REPORTS, keys)
    result = check_inference(REPORTS, ordinary, swaps, include_reconstruction=True)
    result['count_rows'] = count_rows
    write(out / 'count-audit.json', result)
    headline(stats, out / 'release-summary.svg')
    require(digest(out / 'release-summary.svg') == digest(REPORTS / 'figures/release-summary.svg'), 'headline figure differs')
    return result


def compare_values(actual, expected, key='result'):
    import math
    if isinstance(expected, dict):
        actual = {str(field): value for field, value in actual.items()}
        require(set(actual) == set(expected), f'keys differ at {key}')
        for field, value in expected.items():
            compare_values(actual[field], value, f'{key}/{field}')
    elif isinstance(expected, (tuple, list)):
        require(len(actual) == len(expected), f'length differs at {key}')
        for i, (a, b) in enumerate(zip(actual, expected)):
            compare_values(a, b, f'{key}/{i}')
    elif isinstance(expected, float):
        require(math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-10), f'numeric value differs at {key}')
    else:
        require(actual == expected, f'value differs at {key}')


def audit_ledger(bundle, inventory):
    ledger = [json.loads(line) for line in (bundle / 'metadata/events.jsonl').read_text().splitlines()]
    closure = json.loads((bundle / 'metadata/closure.json').read_text())
    allocation = json.loads((bundle / 'metadata/allocation.json').read_text())
    require(closure['status'] == 'complete' and closure['end'] == ledger[-1], 'closure differs from ledger')
    events = {tuple(e[k] for k in ('draw', 'width', 'family', 'mode')): e['record_sha256']
              for e in ledger if e['kind'] == 'case_verified'}
    require(events == {tuple(r['key']): r['result_sha256'] for r in inventory}, 'ledger checkpoints differ')
    exits = [e['status'] for e in ledger if e['kind'] == 'worker_end']
    require(sorted(exits) == [-15] + [0] * 544, 'worker dispositions differ')
    recovery = next(e for e in ledger if e['kind'] == 'heartbeat_recovery_review')
    stopped = json.loads((bundle / 'metadata/interruption.json').read_text())
    require(stopped['end'] in ledger and recovery['checkpoints_verified'] == 512
            and recovery['original_deadline_ns'] == allocation['execution_deadline_ns'], 'recovery differs')
    return allocation['fingerprint']


def confirmed(bundle, out):
    import numpy as np
    from scripts import phase04b_analysis as frozen
    from scripts.phase04b_diagnostics import population as population_diagnostics, summaries
    from scripts.phase04b_export import select_accuracy
    from scripts.phase04b_review_figures import temporal_profiles
    from scripts.phase04a_audit import archive_roundtrip, write_descriptive
    from sqsn import confirmatory as con, population as pop, reservoir
    from sqsn.population_stats import audit_evidence, matched

    manifest = check_manifest(bundle)
    require(manifest['cohort'] == 'confirmation', 'wrong confirmation bundle')
    origin = manifest['private_source_sha256']
    custody = json.loads((bundle / 'metadata/custody.json').read_text())
    require(custody['freeze_sha256'] == origin['freeze.json'] and
            custody['authorization_sha256'] == origin['authorization.json'], 'historical custody digests differ')
    inventory = load(REPORTS, 'ARCHIVES')
    require(digest(bundle / 'metadata/registry.json') == custody['registry_sha256'] ==
            digest(REPORTS / 'PHASE_04B_REGISTRY.json'), 'registry differs')
    registry = json.loads((bundle / 'metadata/registry.json').read_text())
    identity = audit_ledger(bundle, inventory)
    require(identity == con.canonical({'freeze': origin['freeze.json'], 'custody': origin['custody.json']}),
            'cohort fingerprint differs from production binding')
    expected = {(d, *cell) for d in con.DRAWS for cell in pop.ROSTER}
    require(len(inventory) == len(expected) and {tuple(x['key']) for x in inventory} == expected, 'incomplete inventory')
    rows, vectors = [], {}
    checked = witness = 0
    for entry in inventory:
        blob = bundle / entry['path']
        marker = blob.with_name('result.json')
        require(digest(marker) == entry['result_sha256'] and manifest['files'][entry['path']]['sha256'] == entry['packed_sha256'],
                f'manifest or result marker differs for {entry["key"]}')
        row = json.loads(marker.read_text())
        con.validate_cell(row, registry, identity, 'phase04b-independent-v1')
        key = con.cell_key(row)
        require(tuple(entry['key']) == key, 'wrong cell')
        tests, values = archive_roundtrip(blob, row, check_fits=key[0] in ('R01', 'R16'))
        witness += tests
        if values:
            vectors[key[0], key[2]] = values['p16']-values['s16']-values['p128']+values['s128']
        with tempfile.NamedTemporaryFile(dir=out, suffix='.h5') as temporary, gzip.open(blob, 'rb') as stream:
            shutil.copyfileobj(stream, temporary, 1024*1024)
            temporary.flush()
            decisions = audit_evidence(Path(temporary.name), row)
        require(decisions == row['verified_decisions'], 'packed count differs')
        checked += decisions
        rows.append(row)
    grid = matched(rows, expected)
    statistical = con.infer(rows, registry, identity, 'phase04b-independent-v1')
    np.testing.assert_allclose([np.mean([vectors[d, a] for a in ('C', 'D')]) for d in con.DRAWS],
                               statistical['primary']['delta']['pooled']['draws'], rtol=0, atol=1e-12)
    require(checked == 467189688 and witness == 1341440, 'archive checks differ from original totals')
    archived = load(REPORTS, 'STATISTICS')
    compare_values(statistical, archived['primary_and_guards'])
    frozen.accuracy = select_accuracy
    boot = reservoir.rng(con.BOOTSTRAP).integers(16, size=(20_000, 16))
    scaling, sensitivities = frozen.curves_and_contrasts(grid, boot)
    stats = {'primary_and_guards': statistical, 'development_context': archived['development_context'],
             'scaling': scaling, 'sensitivities': sensitivities, 'population': frozen.population_rows(grid)}
    compare_values(stats, archived)
    detail = {**summaries(grid, boot), 'population': population_diagnostics(grid, boot)}
    compare_values(detail, load(REPORTS, 'DIAGNOSTICS'))
    write(out / 'statistics.json', stats)
    write(out / 'diagnostics.json', detail)
    write_descriptive(rows, out)
    # The count stream is portable across gzip container implementations.
    require(digest(out / 'descriptive-counts.csv.gz', gzip.open) ==
            digest(REPORTS / 'PHASE_04B_COUNTS.csv.gz', gzip.open), 'regenerated count stream differs')
    frozen.FIGURES = out
    frozen.result_figure(statistical, stats['development_context'], scaling, stats['population'])
    temporal_profiles(out / 'statistics.json', out / 'phase-04b-temporal.svg')
    for name in ('phase04b_primary.svg', 'phase04b_scaling.svg', 'phase04b_population.svg', 'phase-04b-temporal.svg'):
        require(digest(out / name) == digest(REPORTS / 'figures' / name), f'regenerated figure differs: {name}')
    return {'cells': len(rows), 'decisions': checked, 'saved_model_witness_decisions': witness, 'figures': 4}


def developed(bundle, out):
    from sqsn import population as pop
    from sqsn.population_stats import audit_evidence, cell_key, fixed_contrasts, matched

    manifest = check_manifest(bundle)
    require(manifest['cohort'] == 'development', 'wrong development bundle')
    original = json.loads((bundle / 'metadata/inventory.json').read_text())
    expected = {(d, *cell) for d in pop.DRAWS for cell in pop.ROSTER}
    markers = list((bundle / 'cells').glob('*/*/result.json'))
    require(len(markers) == len(original) == 204, 'development roster is incomplete')
    rows = []
    witnessed = 0
    for path in sorted(markers):
        row = json.loads(path.read_text())
        key = cell_key(row)
        blob = path.with_name('evidence.h5.gz')
        transport = manifest['files'][blob.relative_to(bundle).as_posix()]
        orig = original['/'.join(map(str, key))]
        require(digest(blob) == transport['sha256'] and digest(blob, gzip.open) == row['evidence']['sha256'] == orig['raw_sha256'],
                f'development archive differs at {key}')
        if key[1] == 128 and key[2] in ('C', 'D') and key[3] == 'closed':
            with tempfile.NamedTemporaryFile(dir=out, suffix='.h5') as temporary, gzip.open(blob, 'rb') as stream:
                shutil.copyfileobj(stream, temporary, 1024*1024)
                temporary.flush()
                witnessed += audit_evidence(Path(temporary.name), row)
        rows.append(row)
    stat = fixed_contrasts(matched(rows, expected))
    saved = json.loads((REPORTS / 'PHASE_03B_RESULTS.json').read_text())
    compare_values(stat, saved['fixed'])
    write(out / 'development-contrasts.json', stat)
    return {'cells': len(rows), 'parent_decisions': witnessed}


def verify_source():
    frozen = load(REPORTS, 'FREEZE')
    for name, expected in frozen['source_files'].items():
        path = Path(name)
        require(not path.is_absolute() and '..' not in path.parts and digest(ROOT / path) == expected,
                f'frozen source differs: {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('route', choices=('counts', 'full', 'extract'))
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--confirmation', type=Path)
    parser.add_argument('--development', type=Path)
    parser.add_argument('--asset', type=Path)
    parser.add_argument('--sha256')
    args = parser.parse_args()
    if args.route == 'extract' and not (args.asset and args.sha256):
        parser.error('extract requires --asset and --sha256')
    if args.route == 'full' and not args.confirmation:
        parser.error('full requires --confirmation')
    args.out.mkdir(parents=True, exist_ok=False)
    if args.route == 'extract':
        extract(args.asset, args.sha256, args.out)
        return
    verify_source()
    result = {'counts': counts_only(args.out)}
    if args.route == 'full':
        for name in THREADS:
            os.environ[name] = '1'
        sys.path.insert(0, str(ROOT))
        result['confirmation'] = confirmed(args.confirmation, args.out)
        if args.development:
            result['development'] = developed(args.development, args.out)
    write(args.out / 'audit.json', result)
    print(json.dumps({key: value for key, value in result.items() if key != 'counts'} |
                     {'count_rows': result['counts']['count_rows']}, sort_keys=True))


if __name__ == '__main__':
    main()
