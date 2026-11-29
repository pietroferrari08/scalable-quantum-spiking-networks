"""Render the release summary from registered estimates."""

import argparse
import json
from pathlib import Path

from phase03b_figures import Chart


def headline(stats, path):
    primary = stats['primary_and_guards']['primary']
    development = stats['development_context']['delta']['targets']
    lags = (1, 2, 4, 8)
    blue, gray = '#173c73', '#677787'
    chart = Chart(1120, 450, 'Spike decoding improves while the observation gap widens',
                  'Width-128 fixed histories. Confirmation (16 draws) and development (6 draws) are summarized separately.')
    pooled = primary['delta']['pooled']
    chart.panel(40, 122, 375, 227, 'Registered pooled estimate', 'C and D, four delays', 'Signed closure (pp)',
                ['', 'Confirmatory', ' '], [-8, -6, -4, -2, 0, 2, 4],
                [(blue, False, [('Confirmatory', pooled['mean'], pooled['t95'])])])
    for cutoff in (-2, 2):
        y = 122 + 227 - 39 - (227-55) * (cutoff+8)/12
        chart.line(77, y, 406, y, '#986e32', 1.5, extra='stroke-dasharray="4 4"')
    chart.panel(473, 122, 599, 227, 'Prespecified delay profile', 'Delay (bins)', 'Signed closure (pp)', list(lags),
                [-20, -15, -10, -5, 0, 5, 10], [(color, dash, [(lag, v[f'lag{lag}']['mean'], v[f'lag{lag}']['t95'])
                    for lag in lags]) for color, dash, v in ((blue, False, primary['delta']['by_task']),
                                                                (gray, True, development))])
    chart.legend([('Confirmation', blue, False), ('Development', gray, True), ('Practical boundaries', '#986e32', True)], 379)
    chart.text(35, 408, 'Positive closure means narrowing. Bars show paired 95% Student-t intervals. Delay intervals are pointwise.', size=13)
    chart.write(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stats', type=Path)
    parser.add_argument('figure', type=Path)
    args = parser.parse_args()
    headline(json.loads(args.stats.read_text()), args.figure)


if __name__ == '__main__':
    main()
