"""Audit positive pairwise comparison matrices. Requires numpy.

Input JSON contains: matrices [{id, criteria, printed_matrix, manuscript_weights,
manuscript_cr_percent, ri}]. Printed decimals are never silently replaced.
An explicitly labelled alternative reconstructs lower-triangle reciprocals
from the upper triangle; this is a sensitivity scenario, not an approved change.
"""
import argparse
import json
from pathlib import Path
import numpy as np

def metrics(matrix, ri):
    a = np.asarray(matrix, dtype=float)
    if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] < 3:
        raise ValueError('Expected a square matrix with at least three criteria')
    if not np.all(np.isfinite(a)) or np.any(a <= 0):
        raise ValueError('All entries must be finite and strictly positive')
    if ri <= 0:
        raise ValueError('RI must be positive')
    values, vectors = np.linalg.eig(a)
    index = np.argmax(values.real)
    if abs(values[index].imag) > 1e-10:
        raise ValueError('Unexpected complex principal eigenvalue')
    weights = vectors[:, index].real
    weights = weights / weights.sum()
    if np.any(weights <= 0):
        raise ValueError('Expected positive Perron weights')
    eigenvalue = float(values[index].real)
    if not np.allclose(a @ weights, eigenvalue*weights, rtol=1e-9, atol=1e-10):
        raise ValueError('Eigenvector residual exceeds tolerance')
    n = len(a)
    ci = (eigenvalue-n)/(n-1)
    return {'weights': weights.tolist(), 'lambda_max': eigenvalue,
            'ci': float(ci), 'ri': ri, 'cr_percent': float(100*ci/ri),
            'max_diagonal_error': float(np.max(np.abs(np.diag(a)-1))),
            'max_reciprocity_error': float(np.max(np.abs(a*a.T-1))),
            'column_normalisation_mean_weights': (a/a.sum(axis=0)).mean(axis=1).tolist()}

def audit(config):
    results = []
    for item in config['matrices']:
        a = np.array(item['printed_matrix'], dtype=float)
        if len(item['criteria']) != len(a):
            raise ValueError('Criterion count mismatch')
        reciprocal = a.copy()
        for i in range(len(a)):
            reciprocal[i, i] = 1.0
            for j in range(i+1, len(a)):
                reciprocal[j, i] = 1.0/a[i, j]
        results.append({'id': item['id'], 'criteria': item['criteria'],
                        'manuscript_weights': item['manuscript_weights'],
                        'manuscript_cr_percent': item['manuscript_cr_percent'],
                        'as_printed': metrics(a, item['ri']),
                        'exact_reciprocals_sensitivity_only': metrics(reciprocal, item['ri']),
                        'exact_reciprocal_matrix_sensitivity_only': reciprocal.tolist()})
    return {'method': 'normalised principal right eigenvector',
            'ri_reference': config['ri_reference'], 'results': results}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    config = json.loads(args.input.read_text(encoding='utf-8-sig'))
    result = audit(config)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
