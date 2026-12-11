"""Exercise traversal orders and duplicate labels on explicitly authored small fixtures."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from drishti import extract
from drishti.navigation import discover
from drishti.observations import Observations

DATA=Path(__file__).resolve().parents[1]/"datasets/workflows.json"

def run():
    fixture=json.loads(DATA.read_text(encoding="utf-8"))
    nav={}
    for mode in ("priority","breadth","depth"):
        hits=attempts=0
        for task in fixture["tasks"]:
            base="https://fixture.example.org"
            def transport(url):
                return url,fixture["pages"][url.removeprefix(base)].encode(),"text/html"
            with patch("drishti.navigation.fetch_html",side_effect=transport):
                result=discover(base+"/",task["topic"],max_pages=task["budget"],order=mode)
            hits+=bool(result["matches"] and result["matches"][0]["url"]==base+task["target"])
            attempts+=len(result["attempted"])
        nav[mode]={"successful":hits,"tasks":len(fixture["tasks"]),"pages_fetched":attempts}
    tp=fp=fn=tn=0
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"sample.html"
        for i,case in enumerate(fixture["pairs"]):
            state=Observations(Path(tmp)/str(i))
            for content in (case["a"],case["b"]):
                path.write_text("<p>"+content+"</p>",encoding="utf-8")
                result=extract(file=path,fields=["passages"],observations=state)
            actual=result["duplicate_status"] in ("exact","near")
            expected=case["duplicate"]
            tp+=actual and expected
            fp+=actual and not expected
            fn+=not actual and expected
            tn+=not actual and not expected
    return {"navigation":nav,"duplicates":{"pairs":len(fixture["pairs"]),"tp":tp,"fp":fp,"fn":fn,"tn":tn,
                                            "f1":2*tp/(2*tp+fp+fn),"accuracy":(tp+tn)/(tp+fp+fn+tn)}}

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
