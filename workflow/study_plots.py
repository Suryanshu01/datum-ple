"""Charts for the public-archive audit. Run evidence.py before this file."""
from visuals import canvas, save, lines, diagram, sensitivity, STUDY, INK, BLUE, ORANGE, SLATE, PALE, RED, MINT, plt, np, csv, json
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter

e=json.loads((STUDY/"data/evidence.json").read_text())


def cost():
    with (STUDY/"data/kaggle-models.csv").open() as f:
        data=[r for r in csv.DictReader(f) if r["usd_per_task"]]
    frontier=e["cost"]["frontier"]
    fig=canvas("02   /   COST AND SCORE","The last $4.17 buys 0.008 points on the public frontier",
        "75 priced combinations from the 11 models listed on Kaggle. Each score covers 29 tasks.")
    ax=fig.add_axes([.112,.176,.56,.55])
    ax.set_xscale("log")
    ax.set(xlim=(.003,56),ylim=(-.026,.652),xlabel="Reported USD per task  ·  log scale",ylabel="Mean score")
    ax.xaxis.set_major_locator(FixedLocator([.005,.02,.1,.5,2,10,40]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v,pos:f"{v:g}"))
    lines(ax)
    for rows,color,size in [(data,"#96ADBF",33),(frontier,BLUE,45)]:
        xx=[float(r["usd_per_task"]) for r in rows]
        yy=[float(r["mean_score"]) for r in rows]
        if rows is frontier:ax.step(xx,yy,where="post",lw=1.8,color=BLUE,alpha=.8)
        ax.scatter(xx,yy,s=size,color=color,edgecolor="white",linewidth=.75,zorder=4)
    for x,y,c in [(13.29,.474,ORANGE),(8.84,.591,BLUE),(13.01,.599,INK)]:
        ax.scatter(x,y,s=105,c=c,zorder=6,edgecolor="white",linewidth=1.1)
    ax.legend(handles=[Line2D([0],[0],color=BLUE,lw=2,label="Best at or below budget"),
                       Line2D([0],[0],color="#96ADBF",lw=0,marker="o",label="Other combinations")],
              frameon=False,loc='upper left',fontsize=11.3)
    for j,(lab,c,v,detail) in enumerate([
        ("Opus 5.5  /  Pi",ORANGE,"0.474    $13.29","Published baseline mean"),
        ("Neon  /  Antigravity",BLUE,"0.591      $8.84","44 minutes per task"),
        ("Neon  /  Hermes",INK,"0.599    $13.01","61 minutes per task")]):
        y=.677-.194*j
        fig.text(.711,y,lab,color=c,weight="bold",fontsize=14)
        fig.text(.711,y-.057,v,fontsize=17.4,weight="bold",color=INK)
        fig.text(.711,y-.10,detail,fontsize=11.6,color=SLATE)
    save(fig,STUDY/"02-cost.png","PLE public dev leaderboard, 30 Dec 2026. Two missing prices excluded. Five costs estimated. Different harnesses used at different budgets.")


def failures():
    fig=canvas("03   /   FAILURE BREAKDOWN","Four zero scores, two distinct warning signs",
       "Each block represents one task. The 23 partial results account for 72.9% of the points left on the table.")
    ax=fig.add_axes([.05,.158,.90,.56],xlim=(0,15.7),ylim=(0,6.2))
    ax.axis("off")
    cols=[("full",INK,"Full credit"),("partial","#358995","Partial credit"),("zero_file",ORANGE,"Zero with file"),("zero_empty",RED,"Zero without file")]
    for k,(_,c,n) in enumerate(cols):
        x=[0,3.5,7.5,11.55][k]
        ax.add_patch(Rectangle((x,5.58),.26,.27,color=c))
        ax.text(x+.39,5.71,n,va="center",fontsize=12.8)
    ax.text(15.55,4.91,"Mean score",color=SLATE,ha="right",fontsize=11)
    for i,(tag,r) in enumerate(e['archive']['disciplines'].items()):
        y=4.31-i*1.01
        ax.text(0,y,tag,weight='bold',fontsize=14,va="center")
        ax.text(2.25,y,f"{r['tasks']} tasks",fontsize=12,va="center",color=SLATE)
        m=0
        for key,color,label in cols:
            for _ in range(r[key]):
                ax.add_patch(Rectangle((4.02+m*1.02,y-.29),.91,.58,color=color))
                if key in ['zero_file','zero_empty']:
                    ax.text(4.48+m*1.02,y,"F" if key=="zero_file" else "Ø",color="white",va="center",ha="center",weight="bold")
                m+=1
        ax.text(15.55,y,f"{r['mean']:.3f}",ha='right',va="center",fontsize=15,weight="bold")
    ax.text(0,.16,"F   Routing program present",color=ORANGE,weight="bold",fontsize=13)
    ax.text(5.47,.16,"Ø   No exported file and the last recorded action was a shell call",color=RED,weight="bold",fontsize=13)
    save(fig,STUDY/"03-failures.png","Source   /   Public template manifest and trajectories. Each discipline uses its own task count. The logs do not establish the cause of either routing score.")


def geometry():
    fig=canvas("05   /   PLACEMENT TOLERANCE","A second direction cuts the apparent gain from 34% to 10%",
        "Worst tray-to-busway gap as both systems move independently in plan. Each curve checks 25 pairs.")
    ax=fig.add_axes([.115,.18,.54,.55])
    x=np.linspace(0,12.5,51)
    colors=[SLATE,ORANGE,BLUE]
    for i,r in enumerate(e['geometry']):
        ax.plot(x,r['nominal_mm']-2*x,lw=2.7,c=colors[i])
        ax.scatter(r['xy_limit_mm'],300,s=74,edgecolor='white',c=colors[i],zorder=4)
    ax.axhline(300,c=INK,lw=1.5,ls='--')
    ax.axvline(9,c=SLATE,lw=1,ls=':')
    ax.text(.45,300.65,'Required gap',color=INK,fontsize=11)
    ax.set(xlim=(0,12.5),ylim=(288.8,321),xticks=[0,2,4,6,8,10,12],xlabel="Maximum shift per system on each axis  (±mm)",ylabel="Worst gap  (mm)")
    lines(ax)
    for i,(t,desc) in enumerate([("Original","The entry controls."),("5 mm more spread","The east return controls."),("Also move the return","3.5 mm east, 7 mm longer.")]):
        y=.67-i*.195
        fig.text(.696,y,t,weight="bold",fontsize=14,color=colors[i])
        v=e['geometry'][i]['xy_limit_mm']
        fig.text(.696,y-.059,f"±{v:g} mm",fontsize=19,weight="bold")
        fig.text(.696,y-.105,desc,color=SLATE,fontsize=12.1)
    save(fig,STUDY/"05-placement.png","Independent rigid movement along X and Y. This test covers separation only. The entry tolerance, connections, supports and other obstacles still require review.")


if __name__=="__main__":
    diagram(True)
    cost()
    failures()
    sensitivity()
    geometry()
