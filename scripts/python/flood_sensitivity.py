"""Design flood-weight sensitivity scenarios and compare common-grid scores.

No source raster is modified. Scenarios are diagnostics, not calibrated models.
Run with numpy; audit_ahp_matrices.py must be in the same scripts directory.
"""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from audit_ahp_matrices import metrics

def normalise(weights):
    w = np.asarray(weights, dtype=float)
    if w.ndim != 1 or not np.all(np.isfinite(w)) or np.any(w < 0) or w.sum() <= 0:
        raise ValueError('Weights must be finite, nonnegative, and have a positive sum')
    return w/w.sum()

def build_scenarios(candidate, relative_change=0.20):
    if not 0 < relative_change < 1:
        raise ValueError('Relative perturbation must be between zero and one')
    names = candidate['criteria']
    if len(names) != 5 or len(set(names)) != 5:
        raise ValueError('This sensitivity design expects five unique flood criteria')
    base = normalise(candidate['metrics']['weights'])
    scenarios = []
    def add(name, weights, explanation, extra=None):
        record = {'id': name, 'weights': normalise(weights).tolist(),
                  'purpose': explanation, 'status': 'Diagnostic scenario; not final production parameters'}
        if extra: record.update(extra)
        scenarios.append(record)
    add('reference_provisional', base, 'Author-approved provisional reference; no claim of calibration')
    for criterion, key in [('Slope','slope'), ('Distance to Road','road')]:
        index = names.index(criterion)
        weights = base.copy(); weights[index] = 0
        add('without_'+key+'_renormalised', weights,
            'Remove this criterion and proportionally renormalise the other weights; no new pairwise judgements')
    index = names.index('Slope')
    keep = [i for i in range(len(names)) if i != index]
    matrix = np.asarray(candidate['matrix'], dtype=float)[np.ix_(keep, keep)]
    reduced = metrics(matrix, 0.90)  # classic Saaty RI for four criteria
    weights = np.zeros(len(names)); weights[keep] = reduced['weights']
    add('without_slope_recomputed_ahp', weights,
        'Remove slope and recalculate AHP on the retained reciprocal submatrix; distinct from proportional renormalisation',
        {'reduced_cr_percent': reduced['cr_percent'], 'reduced_ri': 0.90})
    add('equal_weights', np.ones(len(names)), 'Structural benchmark; not a proposed replacement')
    for i, criterion in enumerate(names):
        for direction, factor in [('down',1-relative_change),('up',1+relative_change)]:
            weights = base.copy(); weights[i] *= factor
            add(f'criterion_{i+1}_{direction}', weights,
                f'One-at-a-time relative perturbation of {criterion} by {(factor-1)*100:+.0f}% before renormalisation',
                {'changed_criterion': criterion, 'relative_change_before_renormalisation': factor-1})
    return {'criteria': names, 'reference_status': 'Provisional reference approved 2026-12-02',
            'perturbation_interpretation': 'Exploratory design, not an estimated confidence interval; not percentage-point changes',
            'scenarios': scenarios}

def weighted_score(criteria_scores, weights):
    """criteria_scores shape (n_criteria, ...); all scores already on [0,1].

    Requires a common validity mask for all criteria, including ablated ones,
    so scenario comparisons never change their spatial domain implicitly.
    """
    x = np.asarray(criteria_scores, dtype=float)
    w = normalise(weights)
    if x.ndim < 2 or x.shape[0] != len(w):
        raise ValueError('Score array must have a leading criterion dimension')
    valid = np.all(np.isfinite(x), axis=0)
    if np.any((x[:,valid] < 0) | (x[:,valid] > 1)):
        raise ValueError('Criterion scores must be normalised to [0,1] before aggregation')
    out = np.full(x.shape[1:], np.nan)
    out[valid] = np.clip(np.sum(x[:,valid] * w[:,None], axis=0), 0.0, 1.0)
    return out

def compare_scores(reference, alternative, internal_breaks):
    """Compare arrays on the same grid using four fixed internal class breaks.

    Low-inclusive classes: [0,b1), [b1,b2), ..., [b4,1]. A value exactly
    equal to an internal boundary belongs to the higher class. The same
    breakpoints must be used for every scenario; no per-scenario Jenks fitting.
    """
    ref, alt = np.asarray(reference,dtype=float), np.asarray(alternative,dtype=float)
    if ref.shape != alt.shape:
        raise ValueError('Scenario arrays must have the same shape')
    breaks = np.asarray(internal_breaks,dtype=float)
    if breaks.shape != (4,) or not np.all(np.isfinite(breaks)) or not np.all(np.diff(breaks)>0) or breaks[0]<=0 or breaks[-1]>=1:
        raise ValueError('Provide four strictly increasing internal breaks within (0,1)')
    valid = np.isfinite(ref) & np.isfinite(alt)
    if not np.any(valid):
        raise ValueError('No common valid cells to compare')
    r,a = ref[valid],alt[valid]
    if np.any((r<0)|(r>1)|(a<0)|(a>1)):
        raise ValueError('Aggregated scores must be in [0,1]')
    rc,ac = np.searchsorted(breaks,r,side='right'),np.searchsorted(breaks,a,side='right')
    transition=np.zeros((5,5),dtype=np.int64)
    np.add.at(transition,(rc,ac),1)
    return {'common_cells':int(len(r)), 'mean_absolute_score_difference':float(np.mean(np.abs(a-r))),
            'rmse':float(np.sqrt(np.mean((a-r)**2))),
            'changed_class_fraction':float(np.mean(rc!=ac)),
            'reference_high_very_high_fraction':float(np.mean(rc>=3)),
            'alternative_high_very_high_fraction':float(np.mean(ac>=3)),
            'transition_counts_reference_rows_alternative_columns':transition.tolist()}

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--relative-change',type=float,default=0.20)
    args=parser.parse_args()
    result=build_scenarios(json.loads(args.candidate.read_text(encoding='utf-8-sig')),args.relative_change)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    with args.output.with_suffix('.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f);writer.writerow(['scenario']+result['criteria']+['purpose'])
        for scenario in result['scenarios']:
            writer.writerow([scenario['id']]+scenario['weights']+[scenario['purpose']])
