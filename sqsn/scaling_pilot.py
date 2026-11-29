"""Label-blind end-to-end M2 timing for Phase 03A. No evaluation data loader."""

import argparse
from hashlib import sha256
import io
from itertools import product
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import time

import numpy as np

from . import mechanistic, readout, reservoir, scaling, tasks

FAMILIES=("C","D","nonlinear","adaptive","lif","echo")
WIDTHS=(16,32,64,128,256,512,1024)
GAIN={"C":(.5,.75,.01),"D":(.5,.75,.01),"reset":(.5,.75,.01),
      "nonlinear":(1.5,.25,.0001),"adaptive":(.5,.25,.1),"lif":(1.5,.25,.1),
      "echo":(1.5,.75,.0001)}
BATCH=32
FIT=1024
VALIDATION=2048
CAP=2640
CASE_CAP=150
SUSTAIN=600
PURPOSE="phase03a-feasibility-v1"


def rss():
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if platform.system()=="Darwin" else peak*1024


def guard(directory):
    if rss()>=3*2**30 or shutil.disk_usage(directory).free<12*2**30:
        raise MemoryError("process RSS or free disk cap reached")


def benchmark(directory,width,family,method,mode="closed",panel=False,legacy=False):
    start=time.perf_counter()
    start_cpu=time.process_time()
    net=reservoir.make_network("xor",PURPOSE,"P01",width,2)
    multiply=scaling.sparse_product(net) if method=="csr" else None
    g,r,penalty=GAIN[family]
    if mode=="open":
        r=0.
    quantum=family in ("C","D","reset")
    coherent=family in ("C","reset")
    instrument=reservoir.Instrument(net.beta,net.gamma) if quantum else None
    stats={"simulation_s":0.,"multiplication_s":0.,"fixed_features_s":0.,"terminal_repeats_s":0.,
           "fit_s":0.,"score_s":0.,"archive_s":0.,"covariance_s":0.,"panel_s":0.,"panel_replay_s":0.,
           "updates":0,"panel_heads":0,"panel_score_sets":0,"fit_n":FIT,"validation_n":VALIDATION,
           "separate_primal_s":None}
    bulk_bits=sha256()
    observed_heads={}

    def recurrent(history):
        tick=time.perf_counter()
        result=history@net.recurrent if multiply is None else multiply(history)
        stats["multiplication_s"]+=time.perf_counter()-tick
        return result

    def simulation(bits,ids,part,history=False):
        tick=time.perf_counter()
        result=reservoir.run(mechanistic.inputs(bits),net,family,
             reservoir.seed(PURPOSE,width,part,"history"),ids,g,r,terminal=not history,
             trace=history,instrument=instrument,recurrent_product=recurrent)
        stats["simulation_s"]+=time.perf_counter()-tick
        stats["updates"]+=len(bits)*tasks.BINS*width
        return result

    def collect(bits,ids,part,include_state=True):
        blocks={}
        for i in range(0,len(bits),BATCH):
            if i%(BATCH*8)==0:
                guard(directory)
            chunk=bits[i:i+BATCH]
            obs,(prior,p,drive)=simulation(chunk,ids[i:i+BATCH],part)
            if family!="echo":
                bulk_bits.update(np.packbits(obs.astype(bool)).tobytes())
            tick=time.perf_counter()
            state=mechanistic.bloch(prior,coherent) if quantum else prior
            tiles={"observed":obs}
            if p is not None:
                tiles["probability"]=p
            if include_state:
                tiles["rate"]=obs.sum(1,keepdims=True)
                if quantum:
                    tiles["Z"]=state[...,2]
                    tiles["axis"]=(state*state_axis).sum(axis=-1)
                    tiles["XYZ"]=state.reshape(len(obs),-1)
                else:
                    tiles["state"]=state.reshape(len(obs),-1)
            if p is not None and include_state:
                fixed=g*(mechanistic.inputs(chunk)[:,-1]@net.inputs)+net.bias
                if quantum:
                    branches=instrument.branches(fixed,prior,coherent)
                    mass=(abs(branches)**2 if coherent else branches).sum(axis=-1)
                    value=mass[...,1]/mass.sum(axis=-1)
                else:
                    adaptation=prior[...,1] if family=="adaptive" else np.zeros_like(obs)
                    old=prior[...,0] if family=="adaptive" else prior
                    u=reservoir.uniforms(reservoir.seed(PURPOSE,width,part,"history"),
                                         ids[i:i+BATCH],tasks.BINS,width)[:,-1]
                    _,_,_,value=reservoir.classical_step(family,fixed,old,adaptation,u,emission=True)
                tiles["fixed_p"]=value
            stats["fixed_features_s"]+=time.perf_counter()-tick
            if panel and p is not None:
                tick=time.perf_counter()
                samples=scaling.terminal_means(p,obs,reservoir.seed(PURPOSE,width,part,"extra-terminal"),
                                               ids[i:i+BATCH])
                tiles.update({"K4":samples[4],"K16":samples[16]})
                stats["terminal_repeats_s"]+=time.perf_counter()-tick
            for key,tile in tiles.items():
                blocks.setdefault(key,[]).append(tile)
        return {key:np.concatenate(parts) for key,parts in blocks.items()}

    def fit(x,y,rank=False):
        guard(directory)
        tick=time.perf_counter()
        if method=="dense":
            heads=tuple(readout.fit(x,y[:,j],2,penalty) for j in range(y.shape[1]))
            result=lambda z: np.concatenate([head.decision(z) for head in heads],axis=1)
            model={"dimension":x.shape[1],"active":int(heads[0].active.sum()),"solver":"separate_primal"}
        else:
            head,model=scaling.fit_heads(x,y,penalty,rank)
            result=head.decision
        stats["fit_s"]+=time.perf_counter()-tick
        return result,model

    def predict(head,x):
        tick=time.perf_counter()
        value=head(x)
        if not np.isfinite(value).all():
            raise ArithmeticError("non-finite disposable decoder margin")
        stats["score_s"]+=time.perf_counter()-tick
        return value

    fitset=tasks.episodes("mock","fit",PURPOSE,FIT)
    valset=tasks.episodes("mock","score",PURPOSE,VALIDATION)
    dummy=reservoir.rng(PURPOSE,"independent-dummy-labels").integers(2,size=(FIT,5),dtype=np.uint8)
    state_axis=reservoir.rng(PURPOSE,width,"state-axis").normal(size=(width,3))
    state_axis/=np.linalg.norm(state_axis,axis=-1,keepdims=True)
    train=collect(fitset.bits,fitset.ids,"fit")
    val=collect(valset.bits,valset.ids,"validation")
    shape_info={}
    keys=[key for key in train if key not in ("K4","K16")]
    mask=reservoir.rng(PURPOSE,width,"natural-fixed-dimension").permutation(width)[:16]
    for key in keys:
        observed_heads[key],shape_info[key]=fit(train[key],dummy,rank=True)
        predict(observed_heads[key],val[key])
    if width>16:
        base_keys=("Z","axis","probability","observed") if quantum else (
            ("state","probability","observed") if family!="echo" else ("state","observed"))
        for key in base_keys:
            x=train[key]
            v=val[key]
            if x.shape[1]==2*width:
                cols=np.column_stack((2*mask,2*mask+1)).ravel()
            else:
                cols=mask
            head,_=fit(x[:,cols],dummy)
            predict(head,v[:,cols])
            observed_heads[f"{key}/fixed16"]=(head,cols)
    if panel:
        panel_tick=time.perf_counter()
        sets=scaling.nested_masks(width,PURPOSE)
        projections=reservoir.rng(PURPOSE,width,"projection").choice(
                      [-1.,1.],size=(width,16))
        for m,masks in sets.items():
            for selected in masks:
                for key in ("probability","observed","K4","K16") if family!="echo" else ("observed",):
                    func,_=fit(train[key][:,selected],dummy)
                    predict(func,val[key][:,selected])
                    observed_heads[("panel",key,tuple(selected),False)]=func
                    stats["panel_heads"]+=1
                for key in ("probability","observed") if family!="echo" else ("observed",):
                    q=projections[selected]/np.sqrt(m)
                    func,_=fit(train[key][:,selected]@q,dummy)
                    predict(func,val[key][:,selected]@q)
                    observed_heads[("panel",key,tuple(selected),True)]=func
                    stats["panel_heads"]+=1
                if family!="echo":
                    # Same head intercept and scaling, with separately sampled estimates.
                    fixed_head=observed_heads["panel","observed",tuple(selected),False]
                    for key in ("probability","K4","K16"):
                        predict(fixed_head,val[key][:,selected])
        stats["panel_s"]=time.perf_counter()-panel_tick

    if legacy and quantum and coherent:
        tick=time.perf_counter()
        reference=[readout.fit(train["XYZ"],dummy[:,j],2,penalty) for j in range(dummy.shape[1])]
        legacy_prediction=np.concatenate([h.decision(val["XYZ"]) for h in reference],axis=1)
        stats["separate_primal_s"]=time.perf_counter()-tick
        comparison=observed_heads["XYZ"](val["XYZ"])
        stats["solver_max_margin_abs"]=float(np.max(np.abs(legacy_prediction-comparison)))
        if stats["solver_max_margin_abs"]>1e-10:
            raise ArithmeticError("full-width ridge solver discrepancy")

    for target in mechanistic.TARGETS:
        use,_,alt,placebo=mechanistic.swaps(valset.bits,target)
        # Dummy outcomes remain unused during replay. Predict to price the scoring path.
        for bits in (alt,placebo):
            records=collect(bits,valset.ids[use],"validation")
            for key in keys:
                predict(observed_heads[key],records[key])
            for key in observed_heads:
                if isinstance(key,str) and key.endswith("/fixed16"):
                    fun,cols=observed_heads[key]
                    predict(fun,records[key.split("/")[0]][:,cols])
            if panel:
                tick=time.perf_counter()
                for (key,func) in observed_heads.items():
                    if isinstance(key,tuple):
                        _,tier,selected,projected=key
                        x=records[tier][:,selected]
                        if projected:
                            x=x@(projections[list(selected)]/np.sqrt(len(selected)))
                        predict(func,x)
                        stats["panel_score_sets"]+=1
                stats["panel_replay_s"]+=time.perf_counter()-tick
    repeated=collect(np.repeat(valset.bits[:64],8,axis=0),np.arange(512),"repeated",include_state=False)
    tick=time.perf_counter()
    cube=repeated["observed"].reshape(64,8,width)
    remainder=(cube-cube.mean(axis=1,keepdims=True)).reshape(-1,width)
    covariance=(remainder.T@remainder)/(64*7)
    if not np.isfinite(covariance).all():
        raise ArithmeticError("non-finite repeat covariance")
    stats["covariance_s"]=time.perf_counter()-tick

    observed,trace=simulation(valset.bits[:32],valset.ids[:32],"validation",history=True)
    history=np.stack([row[1] for row in trace],axis=1)
    history=np.packbits(history.astype(bool),axis=-1) if family!="echo" else history
    payload={key:value[:64] for key,value in val.items()}
    payload["bin_history_sample"]=history
    payload["example_ids"]=valset.ids[:64]
    guard(directory)
    tick=time.perf_counter()
    compressed=io.BytesIO()
    np.savez_compressed(compressed,**payload)
    suffix="-panel" if panel else ""
    name=directory/f"witness-{width}-{family}-{method}-{mode}{suffix}.npz"
    with name.open("wb") as handle:
        handle.write(compressed.getbuffer())
        handle.flush()
        os.fsync(handle.fileno())
    stats["archive_s"]=time.perf_counter()-tick
    stats["witness"]={"sha256":sha256(compressed.getbuffer()).hexdigest(),"bytes":len(compressed.getbuffer()),
                      "raw_bytes":sum(a.nbytes for a in payload.values()),"file":name.name}
    stats["fit_and_validation_feature_bytes"]=sum(a.nbytes for a in (*train.values(),*val.values()))
    stats["predicted_full_history_bytes"]=int(FIT+VALIDATION)*24*(
        width*8 if family=="echo" else (width+7)//8)
    stats["fit_shapes"]=shape_info
    stats["ordering_hash"]=tasks.digest(net.recurrent)
    stats["bulk_bit_hash"]=bulk_bits.hexdigest() if family!="echo" else None
    stats["elapsed_s"]=time.perf_counter()-start
    stats["cpu_s"]=time.process_time()-start_cpu
    stats["rss_bytes"]=rss()
    return stats


def path_check(width):
    trial=tasks.episodes("mock","score",PURPOSE,68)
    network=reservoir.make_network("xor",PURPOSE,"P01",width,2)
    features={}
    for family in FAMILIES:
        g,r,_=GAIN[family]
        key=reservoir.seed(PURPOSE,width,"numeric")
        sparse=scaling.sparse_product(network)
        ordinary,dense=reservoir.run(trial.inputs,network,family,key,trial.ids,g,r,trace=True)
        order=np.r_[67:0:-1,0]
        left,alternate=reservoir.run(trial.inputs[order],network,family,key,trial.ids[order],g,r,
                                     trace=True,recurrent_product=sparse)
        inverse=np.argsort(order)
        if family=="echo":
            np.testing.assert_allclose(ordinary,left[inverse],rtol=0,atol=1e-12)
        else:
            np.testing.assert_array_equal(ordinary,left[inverse])
        final,_=reservoir.run(trial.inputs[-3:],network,family,key,trial.ids[-3:],g,r,terminal=True,
                              recurrent_product=sparse)
        np.testing.assert_allclose(ordinary[-3:],final,rtol=0,atol=1e-12)
        maxima=[]
        for index,tolerance in ((0,1e-12),(1,1e-12),(2,1e-10),(3,1e-12)):
            outputs=[float(np.max(abs(a[index]-b[index][inverse]))) for a,b in zip(dense,alternate)
                     if a[index] is not None]
            gap=max(outputs,default=0.)
            if gap>tolerance:
                raise ArithmeticError(f"layout discrepancy at width {width}, {family}, trace {index}")
            if index==1 and family!="echo" and gap>0:
                raise ArithmeticError(f"layout changed sampled spike at width {width}, {family}")
            maxima.append(gap)
        features[family]=maxima
    return features


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger",type=Path)
    args=parser.parse_args()
    launch=time.perf_counter()
    launch_cpu=time.process_time()
    location=args.ledger.parent
    if shutil.disk_usage(location).free<12*2**30 or rss()>=3*2**30:
        raise SystemExit("insufficient headroom for pilot")
    def deadline(signum,frame):
        raise TimeoutError("timed benchmark reached its wall-time deadline")
    signal.signal(signal.SIGALRM,deadline)
    with args.ledger.open("x") as output:
        def write(kind,**detail):
            output.write(json.dumps({"kind":kind,**detail},allow_nan=False)+"\n")
            output.flush()

        def timed(width,family,method,mode="closed",panel=False,block="matrix"):
            identity={"width":width,"family":family,"method":method,"mode":mode,"panel":panel,"block":block}
            elapsed=time.perf_counter()-launch
            if elapsed>=CAP-10:
                raise TimeoutError("pilot remaining time insufficient for another case")
            write("attempt",**identity)
            tick=time.perf_counter()
            signal.setitimer(signal.ITIMER_REAL,min(CASE_CAP,CAP-elapsed))
            try:
                result=benchmark(location,width,family,method,mode,panel,
                                 legacy=block=="matrix" and family=="C" and method=="csr")
                write("timing",**identity,**result)
                return result
            except Exception as err:
                write("failed",**identity,reason=f"{type(err).__name__}: {err}",
                      elapsed_s=time.perf_counter()-tick,rss_bytes=rss())
                raise
            finally:
                signal.setitimer(signal.ITIMER_REAL,0)

        previous=0.
        last=0
        for width in WIDTHS:
            if width>128 and (8*previous>=CASE_CAP or 8*previous*12>CAP-(time.perf_counter()-launch)):
                write("stop",width=width,reason="conservative pilot doubling headroom failed",
                      slower_preceding_case_s=previous)
                break
            try:
                write("numeric",width=width,trace_abs_residuals=path_check(width),rss_bytes=rss())
                data={}
                for method in ("dense","csr"):
                    for family in FAMILIES:
                        data[method,family]=timed(width,family,method)
                for family in FAMILIES[:-1]:
                    if data["dense",family]["bulk_bit_hash"]!=data["csr",family]["bulk_bit_hash"]:
                        raise ArithmeticError(f"full bulk spike digest differs at {width}/{family}")
                write("bulk_equivalence",width=width,families=list(FAMILIES[:-1]))
                previous=max(row["elapsed_s"] for row in data.values())
                if width==16:
                    for mode in ("closed","open"):
                        timed(width,"reset","csr",mode,block="anchor")
                if width==128:
                    for family in ("C","D"):
                        timed(width,family,"csr","open",block="anchor")
                    for family in FAMILIES:
                        timed(width,family,"csr",panel=True,block="fixed-parent")
                    start=time.perf_counter()
                    count=0
                    while time.perf_counter()-start<SUSTAIN:
                        w,f,method=((64,"D","dense"),(128,"C","csr"),(128,"nonlinear","csr"),
                                    (128,"echo","dense"))[count%4]
                        timed(w,f,method,block="sustained")
                        count+=1
                    write("sustained",elapsed_s=time.perf_counter()-start,cases=count,rss_bytes=rss())
                last=width
            except (MemoryError,TimeoutError,ArithmeticError,AssertionError,np.linalg.LinAlgError) as err:
                write("stop",width=width,reason=f"{type(err).__name__}: {err}")
                break
        write("complete",last_completed_width=last,elapsed_s=time.perf_counter()-launch,
              cpu_s=time.process_time()-launch_cpu,rss_bytes=rss(),
              free_bytes=shutil.disk_usage(location).free)


if __name__=="__main__":
    main()
