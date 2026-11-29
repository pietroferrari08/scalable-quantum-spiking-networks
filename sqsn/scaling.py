"""Same-graph recurrence and shared-factorization ridge for the scaling pilot."""

from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve, eigvalsh
from scipy.sparse import csr_matrix

from . import reservoir


def sparse_product(network):
    weights = csr_matrix(network.recurrent.T)
    return lambda history: (weights @ history.T).T


@dataclass(frozen=True)
class Heads:
    mean: np.ndarray
    scale: np.ndarray
    active: np.ndarray
    weights: np.ndarray
    intercept: np.ndarray
    intercept_only: bool

    def decision(self, inputs):
        if self.intercept_only:
            return np.broadcast_to(self.intercept,(len(inputs),len(self.intercept)))
        return ((inputs[:,self.active]-self.mean)/self.scale) @ self.weights + self.intercept


def fit_heads(inputs, labels, penalty, rank=False):
    """Fit multiple binary one-hot targets with the existing ridge scaling."""
    if (inputs.ndim!=2 or labels.ndim!=2 or len(inputs)!=len(labels) or not len(inputs)
            or not np.isfinite(inputs).all() or not np.isin(labels,(0,1)).all()
            or not np.isfinite(penalty) or penalty<=0):
        raise ValueError("invalid scaling ridge inputs or penalty")
    std=inputs.std(axis=0)
    active=std>1e-12
    scale=std[active]
    x=inputs[:,active]
    mean=x.mean(axis=0)
    x=(x-mean)/scale
    y=np.eye(2)[labels.astype(int)].reshape(len(x),-1)
    intercept=y.mean(axis=0)
    centered=y-intercept
    d=x.shape[1]
    info={"dimension":inputs.shape[1],"active":d,"solver":"intercept"}
    if not d:
        return Heads(mean,scale,active,np.empty((0,len(intercept))),intercept,True),info
    dual=d>len(x)
    gram=x@x.T if dual else x.T@x
    reg=len(x)*penalty
    if rank:
        values=eigvalsh(gram)
        cutoff=(max(x.shape)*np.finfo(float).eps)*max(values[-1],0)
        info["gram_rank_at_epsilon"]=int(np.sum(values>cutoff))
        values=np.maximum(values,0)
        info["effective_df"]=float(np.sum(values/(values+reg)))
    gram.flat[::len(gram)+1]+=reg
    factors=cho_factor(gram,lower=True,overwrite_a=True,check_finite=False)
    weights=x.T@cho_solve(factors,centered,check_finite=False) if dual else cho_solve(
        factors,x.T@centered,check_finite=False)
    info["solver"]="dual" if dual else "primal"
    return Heads(mean,scale,active,weights,intercept,False),info


def terminal_means(probability, actual, key, ids):
    """Reuse one actual terminal bit and draw additional conditional bits."""
    if probability.shape!=actual.shape or len(actual)!=len(ids) or not np.all((actual==0)|(actual==1)):
        raise ValueError("terminal means require aligned Bernoulli records")
    extra=reservoir.uniforms(key,ids,15,probability.shape[1])<probability[:,None,:]
    return {1:actual,4:(actual+extra[:,:3].sum(axis=1))/4,16:(actual+extra.sum(axis=1))/16}


def nested_masks(width, address):
    """Four label-free prefix panels, with one panel at full width."""
    orders=[reservoir.rng("scaling-mask",address,r).permutation(width) for r in range(4)]
    return {m:[order[:m] for order in orders if m<width or order is orders[0]]
            for m in (16,32,64,128,256,512,1024) if m<=width}
