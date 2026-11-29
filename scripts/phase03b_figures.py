"""Render vector figures directly from the checked-in Phase 03B source tables."""

import argparse
import csv
from html import escape
import json
from pathlib import Path
from statistics import mean, stdev
from math import sqrt

COLORS={"C":"#173c73","D":"#a85d15","nonlinear":"#246f78","adaptive":"#7a4887",
        "lif":"#636a75","echo":"#42844c","p":"#3c71a7","spike":"#c45439",
        "XYZ":"#6b4c9a","Z":"#198179","external_p":"#66727f","K4":"#38854f","K16":"#905898"}
LABELS={"C":"Coherent","D":"Dephased","nonlinear":"Nonlinear Bernoulli","adaptive":"Adaptive logistic",
        "lif":"LIF","echo":"Echo","p":"Exact probability","spike":"Native spike",
        "XYZ":"Internal XYZ","Z":"Internal Z","external_p":"External-only p","K4":"K=4","K16":"K=16"}


def esc(s):
    return escape(str(s),quote=True)


def format_tick(x):
    return f"{x:.2f}".rstrip("0").rstrip(".") if abs(x)<10 else f"{x:g}"


class Chart:
    def __init__(self,w,h,title,sub):
        self.w,self.h=w,h
        self.commands=[]
        self.add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img">')
        self.add(f"<title>{esc(title)}</title><desc>{esc(sub)}</desc>")
        self.add(f'<rect width="{w}" height="{h}" fill="#ffffff"/>')
        self.text(35,39,title,size=24,weight=700)
        self.text(35,65,sub,size=13,color="#4a5665")

    def add(self,x):
        self.commands.append(x)

    def text(self,x,y,label,size=13,color="#233243",anchor="start",weight=400):
        self.add(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                 f'text-anchor="{anchor}" font-family="system-ui,Arial,sans-serif">{esc(label)}</text>')

    def line(self,x,y,x2,y2,color="#cdd5df",width=1,extra=""):
        self.add(f'<path d="M{x:.2f},{y:.2f} L{x2:.2f},{y2:.2f}" fill="none" '
                 f'stroke="{color}" stroke-width="{width}" {extra}/>')

    def panel(self,x,y,w,h,name,xlabel,ylabel,ticks,ys,series):
        self.text(x,y-13,name,size=16,weight=650)
        self.text(x,y+3,ylabel,size=11,color="#677584")
        top=y+16
        bottom=y+h-39
        left=x+37
        right=x+w-9
        lo,hi=min(ys),max(ys)
        px=lambda step:left+(right-left)*ticks.index(step)/max(1,len(ticks)-1)
        py=lambda val:bottom-(bottom-top)*(val-lo)/(hi-lo)
        for t in ys:
            self.line(left,py(t),right,py(t),"#e0e5ec",1)
            self.text(left-7,py(t)+4,format_tick(t),size=11,anchor="end",color="#576675")
        for t in ticks:
            self.line(px(t),bottom,px(t),bottom+4)
            self.text(px(t),bottom+18,t,size=11,anchor="middle",color="#576675")
        self.text((left+right)/2,bottom+34,xlabel,size=12,anchor="middle")
        for color,dashes,points in series:
            for xx,value,bounds in points:
                if bounds is not None:
                    lower,upper=(max(lo,bounds[0]),min(hi,bounds[1]))
                    self.line(px(xx),py(lower),px(xx),py(upper),color,1,extra='opacity=".65"')
                    for yb in (lower,upper):
                        self.line(px(xx)-3,py(yb),px(xx)+3,py(yb),color,1,extra='opacity=".65"')
            for (a,b,_),(c,d,_) in zip(points,points[1:]):
                self.line(px(a),py(b),px(c),py(d),color,2.25,extra='stroke-dasharray="6 4"' if dashes else "")
            for xx,value,bounds in points:
                self.add(f'<circle cx="{px(xx):.2f}" cy="{py(value):.2f}" r="3.5" fill="{color}" '
                         'stroke="#ffffff" stroke-width="1"/>')

    def legend(self, items, y):
        x=35
        for title,color,dash in items:
            self.line(x,y-4,x+25,y-4,color,2.5,extra='stroke-dasharray="6 4"' if dash else "")
            self.text(x+32,y,title,size=12)
            x+=44+len(title)*6.3

    def write(self,path):
        self.add("</svg>")
        path.write_text("\n".join(self.commands)+"\n")


class FigureData:
    def __init__(self,out):
        with (out/"PHASE_03B_CURVES.csv").open() as stream:
            self.curves={}
            self.draw_accuracy={}
            for row in csv.DictReader(stream):
                if row["partition"]!="validation" or row["fit_n"]!="1024":
                    continue
                key=(row["design"],row["feedback"],row["family"],int(row["network"]),int(row["observed"]),
                     row["kind"],row["tier"],row["target"])
                self.curves[key]=(float(row["mean"]),(float(row["t95_lo"]),float(row["t95_hi"])))
                self.draw_accuracy[key]=[float(row[f"M{i:02}"]) for i in range(1,7)]
        with (out/"PHASE_03B_POPULATION.csv").open() as stream:
            self.population=list(csv.DictReader(stream))
        self.summary=json.loads((out/"PHASE_03B_RESULTS.json").read_text())
        self.widths=self.summary["widths"]

    def series(self,design,family,sizes,tier,target,kind="native",mode="closed"):
        ticks=[m if design=="fixed" else n for n,m in sizes]
        return [(tick,*self.curves[design,mode,family,n,m,kind,tier,target])
                for tick,(n,m) in zip(ticks,sizes,strict=True)]

    def pop(self,family,widths,tier,norm=True):
        series=[]
        for n in widths:
            rows=[r for r in self.population if r["family"]==family and r["feedback"]=="closed"
                  and int(r["network"])==n and int(r["observed"])==n and r[tier]]
            if rows:
                estimate=mean(float(r[tier]) for r in rows)/(n if norm else 1)
                series.append((n,estimate,None))
        return series


def fixed_figure(data,out):
    x=[16,32,64,128]
    f=Chart(1210,686,"Fixed-history observation scaling",
            "Width-128 recurrent trajectories are shared across terminal masks. Six paired development draws with 95% t intervals.")
    for i,fam in enumerate(("C","D")):
        for j,t in enumerate(("lag1","lag2","lag4","lag8")):
            series=[(COLORS[k],False,data.series("fixed",fam,[(128,m) for m in x],k,t))
                    for k in ("XYZ","p","spike")]
            f.panel(35+j*294,112+i*245,270,218,f"{LABELS[fam]}  ·  {t[3:]} {'bin' if t=='lag1' else 'bins'}","Observed neurons",
                    "Accuracy (%)",x,[40,50,60,70,80,90,100],series)
    f.legend([(LABELS[s],COLORS[s],False) for s in ("XYZ","p","spike")],660)
    f.write(out/"phase03b_fixed_history.svg")


def natural_figure(data,out):
    widths=data.widths
    f=Chart(1200,670,"Natural network scaling",
        "Each actual width has its own graph. Full readout and the matched fixed-16 head use the same network at each width.")
    for i,tier in enumerate(("p","spike")):
        for j,mask in enumerate(("full","fixed16")):
            x=35+j*580
            y=112+i*245
            series=[]
            for family in ("C","D","nonlinear","adaptive","lif"):
                series.append((COLORS[family],False,data.series("natural",family,
                    [(n,n if mask=="full" else 16) for n in widths],tier,"copy_mean")))
            endpoints=[45,50,55,60,65,70,75,80,85]
            f.panel(x,y,540,220,f"{LABELS[tier]}  ·  {'full' if j==0 else 'fixed-16'}","Actual neurons",
                    "Mean copy accuracy (%)",widths,endpoints,series)
    f.legend([(LABELS[k],COLORS[k],False) for k in ("C","D","nonlinear","adaptive","lif")],645)
    f.write(out/"phase03b_natural.svg")


def branch_figure(data,out):
    x=[1,2,4,8]
    f=Chart(1200,438,"Temporal memory and observation tiers",
            "Full width-128 heads on natural closed trajectories. Exact probability and XYZ use simulator-privileged access.")
    for i,family in enumerate(("C","D")):
        series=[]
        for tier in ("XYZ","Z","p","spike","external_p","K4","K16"):
            points=[(lag,*data.curves["fixed","closed",family,128,128,"native",tier,f"lag{lag}"]) for lag in x]
            series.append((COLORS[tier],tier in ("external_p","K4","K16"),points))
        f.panel(35+580*i,117,540,248,LABELS[family],"Queried lag (bins)","Accuracy (%)",x,
                [40,50,60,70,80,90,100],series)
    f.legend([(LABELS[key],COLORS[key],key in ("external_p","K4","K16")) for key in
              ("XYZ","Z","p","spike","external_p","K4","K16")],411)
    f.write(out/"phase03b_memory_profiles.svg")


def gap_figure(data,out):
    figure=Chart(1200,430,"Probability-to-spike decoding gaps",
                 "Gap = probability accuracy − spike accuracy, averaged over the four copy lags. Whiskers are paired 95% t intervals.")
    models=("C","D","nonlinear","adaptive","lif")
    for i,design in enumerate(("fixed","natural")):
        sizes=[16,32,64,128] if design=="fixed" else data.widths
        series=[]
        for family in models:
            values=[]
            for size in sizes:
                for_n=128 if design=="fixed" else size
                get=lambda tier:data.draw_accuracy[design,"closed",family,for_n,size,"native",tier,"copy_mean"]
                d=[a-b for a,b in zip(get("p"),get("spike"),strict=True)]
                center=mean(d)
                half=2.57058183661474*stdev(d)/sqrt(len(d))
                values.append((size,center,(center-half,center+half)))
            series.append((COLORS[family],False,values))
        lower=min(-5,5*int(min(v[2][0] for _,_,rows in series for v in rows)//5))
        upper=max(25,5*(1+int(max(v[2][1] for _,_,rows in series for v in rows)//5)))
        figure.panel(35+580*i,112,540,250,"Fixed history at N=128" if i==0 else "Natural width",
                     "Observed neurons" if i==0 else "Actual neurons","Signed gap (pp)",sizes,
                     list(range(lower,upper+1,5)),series)
    figure.legend([(LABELS[k],COLORS[k],False) for k in models],400)
    figure.write(out/"phase03b_gap.svg")


def population_figure(data,out):
    widths=data.widths
    f=Chart(1200,405,"Diversity and conditional correlations",
            "Each estimate uses 64 identical-input backgrounds with eight natural trajectories per draw. Curves are draw means.")
    families=("C","D","nonlinear","adaptive")
    for i,tier in enumerate(("spike_within_pr","p_within_pr","spike_within_pair_r")):
        norm="pr" in tier
        series=[(COLORS[fam],False,data.pop(fam,widths,tier,norm)) for fam in families]
        ys=[0,.25,.5,.75,1] if norm else [-.02,0,.02,.04,.06,.08]
        if not norm:
            values=[v for _,_,a in series for _,v,_ in a]
            if values:
                lo=min(-.02,min(values)-.01)
                hi=max(.05,max(values)+.01)
                ys=[lo+(hi-lo)*k/5 for k in range(6)]
        f.panel(35+390*i,112,352,222,("Spikes","Exact probability","Signed spike correlations")[i],
                "Actual network width","Participation ratio / N" if norm else "Mean signed Pearson r",
                widths,ys,series)
    f.legend([(LABELS[k],COLORS[k],False) for k in families],375)
    f.write(out/"phase03b_population.svg")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports",type=Path)
    args=p.parse_args()
    data=FigureData(args.reports)
    out=args.reports/"figures"
    out.mkdir(exist_ok=True)
    for draw in (fixed_figure,natural_figure,branch_figure,gap_figure,population_figure):
        draw(data,out)


if __name__=="__main__":
    main()
