"""Explicit criterion scoring on arrays; does not read or overwrite source rasters.

Thresholds are inputs, not inferred from map colours or integer category codes.
Scores returned on 1..5; call normalise_scores for the sensitivity engine.
"""
import numpy as np

def continuous_scores(values, internal_breaks, direction, valid_range=None):
    x=np.asarray(values,dtype=float)
    breaks=np.asarray(internal_breaks,dtype=float)
    if breaks.shape!=(4,) or not np.all(np.isfinite(breaks)) or not np.all(np.diff(breaks)>0):
        raise ValueError('Provide four finite increasing internal thresholds')
    if direction not in ['increasing','decreasing']:
        raise ValueError('Direction must be increasing or decreasing')
    valid=np.isfinite(x)
    if valid_range is not None:
        lower,upper=valid_range
        if lower>=upper:
            raise ValueError('Invalid physical range')
        if np.any((x[valid]<lower)|(x[valid]>upper)):
            raise ValueError('Values exceed the stated physical range; check input units and NoData first')
    out=np.full(x.shape,np.nan)
    classes=np.searchsorted(breaks,x[valid],side='right')
    out[valid]=classes+1 if direction=='increasing' else 5-classes
    return out

def categorical_scores(values, scores_by_code, excluded_codes=(), nodata_codes=()):
    x=np.asarray(values,dtype=float)
    mapping={int(k):v for k,v in scores_by_code.items()}
    excluded={int(k) for k in excluded_codes};nodata={int(k) for k in nodata_codes}
    if set(mapping)&(excluded|nodata):
        raise ValueError('A category cannot be scored and excluded/NoData simultaneously')
    if any(v is None or not np.isfinite(v) or not 1<=v<=5 for v in mapping.values()):
        raise ValueError('Every included category requires an explicitly validated score in [1,5]')
    valid=np.isfinite(x)
    if np.any(x[valid]!=np.floor(x[valid])):
        raise ValueError('Categorical raster contains noninteger values')
    codes=set(np.unique(x[valid]).tolist())
    unknown=codes-set(mapping)-excluded-nodata
    if unknown:
        raise ValueError(f'Unmapped categories: {sorted(unknown)}; do not infer labels or scores')
    out=np.full(x.shape,np.nan)
    for code,score in mapping.items():out[valid&(x==code)]=score
    return out

def normalise_scores(scores):
    x=np.asarray(scores,dtype=float)
    valid=np.isfinite(x)
    if np.any((x[valid]<1)|(x[valid]>5)):
        raise ValueError('Expected criterion scores on [1,5]')
    return (x-1)/4
