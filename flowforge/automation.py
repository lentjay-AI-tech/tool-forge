"""Watchdog tick: process queue, never exceed allowances, local fallback so pipelines never stall."""
try:
 from engine import Ledger,Queue,dispatch
except ImportError:
 from flowforge.engine import Ledger,Queue,dispatch
def tick():
    q,l=Queue(),Ledger(); done=0
    while (j:=q.next()):
        dispatch(j,l); q.save(); done+=1
        if j["status"]=="queued_no_allowance": break
    return {"processed":done,"queued":sum(1 for j in q.jobs if j["status"].startswith("queued"))}
if __name__=="__main__": print(tick())
