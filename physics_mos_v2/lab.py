"""Offline archive/training CLI. All artifacts saved as strict JSON, no networking."""
import argparse,json
from pathlib import Path
from .archive import archive_rows,join
from .metar import parse
from .mos21 import train,evaluate

def load(path):return json.loads(Path(path).read_text(encoding="utf-8"))
def save(path,data):
    p=Path(path)
    # Exclusive creation avoids overwriting source or previous result.
    content=json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2)
    with p.open("x",encoding="utf-8") as f:f.write(content+"\n")
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("archive");a.add_argument("--raw",required=True);a.add_argument("--airport",required=True);a.add_argument("--issued-at",required=True)
    m=sub.add_parser("metar");m.add_argument("--input",required=True,help="JSON list with report, observed_at, available_at")
    j=sub.add_parser("join");j.add_argument("--forecasts",required=True);j.add_argument("--observations",required=True)
    t=sub.add_parser("train");t.add_argument("--pairs",required=True);t.add_argument("--cutoff",required=True);t.add_argument("--min-samples",type=int,required=True)
    e=sub.add_parser("evaluate");e.add_argument("--pairs",required=True);e.add_argument("--profile",required=True)
    for x in (a,m,j,t,e):x.add_argument("--output",required=True)
    x=p.parse_args()
    if x.command=="archive":result=archive_rows(load(x.raw),x.airport,x.issued_at)
    elif x.command=="metar":result=[parse(r["report"],r["observed_at"],r["available_at"]) for r in load(x.input)]
    elif x.command=="join":result=join(load(x.forecasts),load(x.observations))
    elif x.command=="train":result=train(load(x.pairs),x.cutoff,x.min_samples)
    else:result=evaluate(load(x.pairs),load(x.profile))
    save(x.output,result)
if __name__=="__main__":main()
