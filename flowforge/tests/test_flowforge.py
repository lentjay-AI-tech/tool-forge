import sys,os; sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from engine import scene,Ledger,Queue,dispatch,ACCOUNTS
def test_scene(): s=scene("a lighthouse at dawn",ingredients=["owner avatar"]); assert "lighthouse" in s["flow_prompt"] and s["duration"]==8
def test_ledger_hard_stop(tmp_path=None):
    import tempfile; p=tempfile.mktemp(); l=Ledger(p); l.set_credits(ACCOUNTS[0],1)
    assert l.pick()==ACCOUNTS[0]; l.spend(ACCOUNTS[0]); assert l.pick() is None
def test_queue_local_fallback():
    import tempfile,os; os.chdir(tempfile.mkdtemp())
    q=Queue(); j=q.add(scene("test waves",duration=4)); dispatch(j,Ledger())
    assert j["status"]=="done_local" and os.path.getsize(j["out"])>10000
