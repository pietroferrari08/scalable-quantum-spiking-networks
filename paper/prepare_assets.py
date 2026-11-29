"""Copy validated figure geometry to PDF and format the archived paired table."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from xml.etree import ElementTree as ET


PAPER = Path(__file__).resolve().parent
FIGURES = {
    'development-memory': 'phase03b_memory_profiles.svg',
    'primary-summary': 'release-summary.svg',
    'confirmation-temporal': 'phase-04b-temporal.svg',
    'confirmation-controls': 'phase04b_scaling.svg',
    'confirmation-population': 'phase04b_population.svg',
}
SVG = 'http://www.w3.org/2000/svg'
TEXT = f'{{{SVG}}}text'
TYPE_SIZES = {'11': '14', '12': '15', '13': '15', '16': '19', '24': '26'}
CONTRAST = {
    '#233243': '#192536', '#4a5665': '#354352', '#677584': '#354352', '#576675': '#354352',
    '#3c71a7': '#205886', '#c45439': '#a23924', '#198179': '#126a63', '#38854f': '#266739',
    '#905898': '#77467e', '#a85d15': '#8d4c09', '#677787': '#4b5b6b', '#66727f': '#475768',
}
LABELS = {
    'development-memory': {
        'Native spike': 'Spike bit', 'Queried lag (bins)': 'Delay (bins)',
        'Full width-128 heads on natural closed trajectories. Exact probability and XYZ use simulator-privileged access.':
            'Development: six matched draws, width 128, closed loop. Exact p and XYZ are simulator readouts.',
    },
    'primary-summary': {
        'Signed closure (pp)': 'Signed gap closure (pp)', 'Confirmation': 'Confirmatory (n=16)',
        'Development': 'Development (n=6)',
        'Width-128 fixed histories. Confirmation (16 draws) and development (6 draws) are summarized separately.':
            'Fixed histories from 128-module networks. Confirmatory and development draws are shown separately.',
    },
    'confirmation-temporal': {
        'Independent means with pointwise 95% paired-draw intervals. Solid: 128 modules. Dashed: 16 modules.':
            'Confirmatory means with pointwise 95% paired intervals. Solid: 128 modules. Dashed: 16 modules.',
        'Committed spikes': 'Spike bits', '128 modules': '128 units', '16 modules': '16 units',
    },
    'confirmation-controls': {
        'p − spike accuracy (pp)': 'Exact-p minus spike accuracy (pp)',
        'Width-128 trajectories': 'Fixed width-128 histories', 'Full natural observations': 'Natural width, all units observed',
        'Observed modules': 'Observed modules (fixed N = 128)',
        'Actual modules': 'Network width (modules)', 'Adaptive logistic': 'Adaptive stochastic',
    },
    'confirmation-population': {
        'Actual modules': 'Network width (modules)', 'Adaptive logistic': 'Adaptive stochastic',
        'Spike decoder': 'Spike readout complexity',
    },
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def manuscript_svg(name, path):
    """Change display labels and styles while retaining archived plot coordinates."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    ET.register_namespace('', SVG)
    root = ET.parse(path).getroot()
    children = list(root)
    legend = [(swatch, label) for swatch, label in zip(children, children[1:])
              if swatch.get('stroke-width') == '2.5' and label.tag == TEXT]
    for node in root.iter():
        for attr in ('fill', 'stroke'):
            if node.get(attr) in CONTRAST:
                node.set(attr, CONTRAST[node.get(attr)])
        if node.get('opacity') == '.65':
            node.set('opacity', '.83')
            node.set('stroke-width', '1.25')
        elif node.get('stroke-width') in ('2.25', '2.5'):
            node.set('stroke-width', '3')
        if node.tag == TEXT:
            size = node.get('font-size')
            node.set('font-size', TYPE_SIZES.get(size, size))
            node.set('font-family', 'Helvetica')
            node.text = LABELS[name].get(node.text, node.text)
    x = 35.0
    for swatch, label in legend:
        y = float(label.get('y')) - 4
        swatch.set('d', f'M{x:.2f},{y:.2f} L{x + 25:.2f},{y:.2f}')
        text_x = x + 32
        label.set('x', f'{text_x:.2f}')
        x = text_x + stringWidth(label.text, 'Helvetica', float(label.get('font-size'))) + 18
    return ET.tostring(root, encoding='utf-8')


def main():
    from reportlab.graphics import renderPDF
    from reportlab.pdfgen.canvas import Canvas
    from svglib.svglib import svg2rlg

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, default=PAPER.parent,
                        help='Path to the verified source snapshot or this repository')
    args = parser.parse_args()
    source = args.snapshot / 'reports'
    checks = dict(line.split(maxsplit=1)[::-1] for line in
                  (PAPER / 'supplementary' / 'SOURCE_SHA256SUMS').read_text().splitlines())
    for path, expected in checks.items():
        if digest(source / path) != expected:
            raise ValueError(f'Archived source fingerprint changed: {path}')

    for name, original in FIGURES.items():
        drawing = svg2rlg(BytesIO(manuscript_svg(name, source / 'figures' / original)))
        if drawing is None:
            raise ValueError(f'Could not parse {original}')
        pdf = Canvas(str(PAPER / 'figures' / f'{name}.pdf'),
                     pagesize=(drawing.width, drawing.height), invariant=True)
        pdf.setTitle(name.replace('-', ' '))
        pdf.setAuthor('Scalable Quantum Spiking Neural Networks project')
        renderPDF.draw(drawing, pdf, 0, 0)
        pdf.showPage()
        pdf.save()

    archive = json.loads((source / 'PHASE_04B_STATISTICS.json').read_text())['primary_and_guards']
    primary = archive['primary']
    columns = [primary[key]['pooled']['draws'] for key in ('spike_gain', 'probability_gain', 'delta')]
    output = ['% Typeset from the archived paired vectors. Values rounded to four decimal places.',
              r'\newcommand{\pairedrows}{%']
    for draw, spike, probability, closure in zip(archive['draws'], *columns, strict=True):
        if abs((spike - probability) - closure) > 1e-10:
            raise ValueError(f'Archived paired components do not match closure for {draw}')
        output.append(f'{draw} & ${spike:+.4f}$ & ${probability:+.4f}$ & ${closure:+.4f}$' + r' \\')
    output.append('}')
    (PAPER / 'supplementary' / 'draw-table.tex').write_text('\n'.join(output) + '\n')


if __name__ == '__main__':
    main()
