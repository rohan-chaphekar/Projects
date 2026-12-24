import numpy as np
import pandas as pd

from .schedule import tenor_years


def curve_pca(levels_pct):
    """PCA of daily curve changes in bp. Returns explained variance ratio, loadings and daily sd per PC."""
    changes = levels_pct.diff().dropna() * 100.0
    cov = np.cov(changes.values, rowvar=False)
    eigval, eigvec = np.linalg.eigh(cov)
    order = np.argsort(eigval)[::-1]
    eigval, eigvec = eigval[order], eigvec[:, order]

    # level up, steepener, belly up
    signs = np.sign([eigvec[:, 0].sum(), eigvec[-1, 1] - eigvec[0, 1],
                     eigvec[len(eigvec) // 2, 2] - 0.5 * (eigvec[0, 2] + eigvec[-1, 2])])
    eigvec[:, :3] *= signs

    names = [f"PC{i + 1}" for i in range(len(eigval))]
    loadings = pd.DataFrame(eigvec, index=levels_pct.columns, columns=names)
    explained = pd.Series(eigval / eigval.sum(), index=names)
    sd = pd.Series(np.sqrt(eigval), index=names)
    return explained, loadings, sd, changes


def pc_shock(loadings, sd, pc, quotes, n_sd=1.0):
    """Map a PC move (n_sd daily standard deviations) onto the OIS quote tenors, flat outside the data range."""
    x = loadings.index.to_numpy(dtype=float)
    y = loadings[pc].to_numpy() * sd[pc] * n_sd
    return {q.tenor: float(np.interp(tenor_years(q.tenor), x, y)) for q in quotes}


def pc_exposure(bucket, shock):
    """Linear P&L of a bucket PV01 profile under a quote shock in bp."""
    s = pd.Series(shock).reindex(bucket.index).fillna(0.0)
    return bucket.mul(s, axis=0).sum()
