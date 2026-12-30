"""Rebuild exact architecture diagrams and public-reference study figures."""
from pathlib import Path
import csv
import json
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
from matplotlib.colors import ListedColormap

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/"reference-study"
INK="#071F40"
BLUE="#116987"
SLATE="#476076"
ORANGE="#C6490A"
MINT="#CBEBE8"
PALE="#F1F6F9"
RED="#B93624"
mpl.rcParams.update({"font.family":"DejaVu Sans","font.size":13,"axes.edgecolor":"#BCCCD4","axes.linewidth":1,
                      "axes.labelcolor":INK,"text.color":INK,"xtick.color":SLATE,"ytick.color":SLATE})


def canvas(no,title,desc,head="DATUM    /    PUBLIC REFERENCE STUDY"):
    fig=plt.figure(figsize=(14,8),facecolor="white")
    fig.text(.05,.93,head,weight=700,fontsize=12,color=BLUE)
    fig.text(.95,.93,no,fontsize=12,color=SLATE,ha="right",weight=600)
    fig.text(.05,.844,title,fontsize=26,weight="bold")
    fig.text(.05,.79,desc,fontsize=14,color=SLATE)
    return fig


def save(fig,where,foot):
    fig.text(.05,.046,foot,color=SLATE,fontsize=10.3)
    fig.savefig(where,dpi=150)
    plt.close(fig)


def node(ax,x,y,w,h,title,content,style=0):
    color=[INK,BLUE,ORANGE][style]
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.005,rounding_size=0.13",
                                 facecolor=PALE,edgecolor="none"))
    ax.add_patch(Rectangle((x,y),.046,h,color=color))
    ax.text(x+.19,y+h-.24,title,fontsize=14.4,color=color,weight="bold",va="top")
    ax.text(x+.19,y+h-.73,content,fontsize=12.4,color=INK,linespacing=1.42,va="top")


def arrow(ax,x1,y1,x2,y2,col=BLUE):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),mutation_scale=17,arrowstyle="-|>",
                                 color=col,linewidth=1.8))


def diagram(ref=False):
    if not ref:
        fig=canvas("01   /   ARCHITECTURE","What happens after the first export?",
            "A second pass reads the brief and saved work with the original design conversation removed.",
            "DATUM    /    CUSTOM HARNESS")
        boxes=[("01   Read the brief","Map outputs and sources.\nInspect files and app records.",0),
               ("02   Build a candidate","Use the declared model.\nRun scripts in the task container.",0),
               ("03   Save the work","Write to the required paths.\nRecord read-only tests.",0),
               ("04   Reopen and replay","Inspect exported files.\nRerun registered checks.",1),
               ("05   Review from scratch","Check a critical assumption.\nRepair and retest if needed.",1),
               ("06   Return results","Send the final message.\nDisclose any unresolved checks.",1)]
        foot="PLE protocol v1   /   One model per run. Substantive tasks enter review when time and turn budget allow. Checks can miss omitted requirements."
        where=ROOT/"media"/"architecture.png"
    else:
        fig=canvas("01   /   ARCHITECTURE","How the reference agent issues a design",
                   "The Pi harness runs inside PLE. The independent geometry study begins after delivery.")
        boxes=[("01   Task received","The evaluator sends the brief,\nworking directory and app list.",0),
               ("02   Pi session","Claude Opus 5.5 selects tools\nthrough the model gateway.",0),
               ("03   Task tools","A relay carries shell, file and\napp requests to the project.",0),
               ("04   Candidate issued","Pi writes deliverables and\nreturns a final message.",1),
               ("05   Archived evidence","Read the manifest and parse\nroute literals without execution.",2),
               ("06   Independent audit","Rebuild 25 segment pairs.\nVary offsets and widths.",2)]
        foot="Source   /   PLE submission-template, commit 22c26a9. Steps 05 and 06 are the author’s offline analysis and do not change the submitted harness."
        where=STUDY/"01-architecture.png"
    ax=fig.add_axes([.05,.135,.90,.59],xlim=(0,12.6),ylim=(0,5.1))
    ax.axis("off")
    for i, (x,y) in enumerate([(0,3.04),(4.48,3.04),(8.96,3.04),(8.96,0.12),(4.48,.12),(0,.12)]):
        node(ax,x,y,3.62,1.79,*boxes[i])
    for x in (3.63,8.11):
        arrow(ax,x,3.93,x+.81,3.93)
        arrow(ax,x+.81,.98,x,.98,ORANGE if ref else BLUE)
    arrow(ax,11.19,3.04,11.19,1.93)
    if ref:
        arrow(ax,8.95,3.23,8.15,3.23)
        ax.text(.08,2.41,"The first four steps are unchanged. The offline audit uses only published outputs.",
                color=ORANGE,fontsize=12,va="center")
    else:
        ax.plot([6.28,6.28,10.77],[1.93,2.45,2.45],lw=1.8,c=ORANGE)
        arrow(ax,10.77,2.45,10.77,3.04,ORANGE)
        ax.text(.08,2.44,"A failed check sends the candidate back for repair.",color=ORANGE,fontsize=12.5,va="center")
    save(fig,where,foot)


def lines(ax):
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="y",color="#DCE7ED",lw=1)
    ax.set_axisbelow(True)


def scatter():
    with open(STUDY/"data"/"leaderboard.csv") as f:
        rows=list(csv.DictReader(f))
    fig=canvas("02   /   SCORE AND COST","The price of changing harnesses depends on the model",
        "Published means over 29 development tasks. Each line joins the same model using Pi and Hermes.")
    ax=fig.add_axes([.113,.165,.827,.54])
    colors=[BLUE,ORANGE,"#5752AC","#557D29"]
    for i,model in enumerate(dict.fromkeys(r["model"] for r in rows)):
        r=[x for x in rows if x["model"]==model]
        x=[float(t["usd_per_task"]) for t in r]
        y=[float(t["mean_score"]) for t in r]
        color=colors[i]
        ax.plot(x,y,c=color,lw=2.4,zorder=2)
        ax.scatter(*([x[0]],[y[0]]),c="white",s=140,edgecolors=color,linewidths=2.5,zorder=4)
        ax.scatter(*([x[1]],[y[1]]),s=130,c=color,marker="D",zorder=5)
        dx,dy=[(-.12,.019),(-.04,-.018),(-2.6,.003),(-.04,.012)][i]
        ax.text(x[0]+dx,y[0]+dy,model,color=color,fontsize=12,ha="left",weight=650)
    ax.set(xlim=(2.6,18.2),ylim=(.417,.618),xlabel="Reported cost per task  (USD)",ylabel="Mean score")
    ax.set_xticks([3,5,7,9,11,13,15,17])
    lines(ax)
    ax.scatter([],[],facecolor="white",edgecolor=INK,lw=2,s=105,label="Pi")
    ax.scatter([],[],c=INK,s=100,marker="D",label="Hermes")
    ax.legend(loc="upper left",frameon=False,ncol=2,handletextpad=.4,fontsize=12)
    save(fig,STUDY/"02-cost.png","Source   /   PLE public dev leaderboard, 29 Dec 2026. Neon on Pi has an estimated cost. Observed pairings do not isolate the effect of spending.")


def losses():
    with open(STUDY/"data"/"public-manifest.csv") as f:
        rows=list(csv.DictReader(f))
    fig=canvas("03   /   FAILURE BREAKDOWN","Partial credit accounts for 72.9% of lost points",
        "Each of the 29 tasks can earn one point. The archive leaves 14.754 points unearned.")
    ax=fig.add_axes([.05,.15,.90,.555],xlim=(0,100),ylim=(0,10))
    ax.axis("off")
    for k,title in [(0,"Recorded outcome"),(24,"Tasks"),(34,"Score shortfall"),(94,"Points lost")]:
        ax.text(k,9.36,title,weight="bold",color=SLATE,fontsize=12,ha="right" if k==94 else "left")
    for n,(c,color) in enumerate([("Partial credit",BLUE),("Zero with file",ORANGE),("Zero without file",RED),("Full credit",INK)]):
        s=[1-float(r["archived_reward"]) for r in rows if r["group"]==c]
        y=7.86-n*1.73
        ax.text(0,y,c,va="center",fontsize=15,weight="bold",color=color)
        ax.text(25.8,y,str(len(s)),ha="right",va="center",fontsize=15)
        ax.barh(y,46,left=34,height=.68,color=PALE)
        ax.barh(y,46*sum(s)/11,left=34,height=.68,color=color)
        ax.text(94,y,f"{sum(s):.3f}",ha="right",va="center",fontsize=15)
    ax.text(0,.56,"Both routing scripts received zero. The other two zeros have no exported project file.",color=INK,fontsize=14)
    save(fig,STUDY/"03-failures.png","Source   /   Pi + Claude Opus 5.5 template manifest, 20 Oct 2026. Archived rewards from two run labels. File presence does not imply validity.")


def sensitivity():
    z=np.zeros((41,41))
    with open(STUDY/"data"/"offset-sweep.csv") as f:
        for row in csv.DictReader(f):
            z[int(row["busway_dy_mm"])+20,int(row["tray_dy_mm"])+20]=float(row["face_gap_mm"])
    fig=canvas("04   /   GEOMETRY TEST","A shared shift hides a relative clearance problem",
        "All 41 common shifts preserve the gap. Independent movement breaks the 300 mm limit in 487 of 1,681 cases.")
    ax=fig.add_axes([.075,.163,.415,.55])
    ax.imshow(z>=300,cmap=ListedColormap(["#F8B88A",MINT]),origin="lower",extent=(-20.5,20.5,-20.5,20.5))
    ax.plot([-20,20],[-20,20],lw=1.7,c=BLUE,ls="--")
    ax.scatter([0,8],[0,-8],s=88,c=[INK,RED],edgecolor="white",lw=1.1,zorder=4)
    ax.set(xlabel="Tray displacement  (mm)",ylabel="Busway displacement  (mm)")
    for n,(title,desc,color) in enumerate([
        ("314.5 mm at the original position","Only 14.5 mm separates the nominal\nchannel gap from its minimum.",INK),
        ("298.5 mm after opposite shifts","Move the tray +8 mm and the busway\n−8 mm. The nearest pair misses by 1.5 mm.",RED),
        ("The central band passes","Orange cells fail. The dashed diagonal\nmeans both systems move together.",BLUE)]):
        y=.652-n*.201
        fig.text(.516,y,title,weight="bold",fontsize=16,color=color)
        fig.text(.516,y-.078,desc,fontsize=13.1,color=SLATE,linespacing=1.45)
    save(fig,STUDY/"04-sensitivity.png","Source   /   Independent perturbation of the archived offset routing script. This is a geometry diagnostic, not a grader replay or a probability estimate.")


if __name__=="__main__":
    diagram()
    diagram(True)
    scatter()
    losses()
    sensitivity()
