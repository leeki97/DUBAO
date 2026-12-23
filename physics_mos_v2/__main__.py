import argparse,json
from pathlib import Path
from .adapter import enrich,timestamp
from .nowcast import persistence
def main():
    parser=argparse.ArgumentParser(description="Offline V2 shadow metadata, no networking")
    for k in ("raw","legacy","output"):parser.add_argument("--"+k,type=Path,required=True)
    parser.add_argument("--profile",type=Path);parser.add_argument("--site",type=Path)
    parser.add_argument("--code",default="VVTX")
    parser.add_argument("--observations",type=Path);parser.add_argument("--issue")
    parser.add_argument("--max-age-minutes",type=float)
    a=parser.parse_args()
    def load(path):return json.loads(path.read_text(encoding="utf-8")) if path else None
    if a.output.exists():parser.error("Refusing to overwrite existing output")
    data=enrich(load(a.legacy),load(a.raw),a.code,profile=load(a.profile),site=load(a.site))
    if any(x is not None for x in (a.observations,a.issue,a.max_age_minutes)):
        if a.observations is None or a.issue is None or a.max_age_minutes is None:parser.error("Specify observations, issue and max age together")
        if a.code!="VVTX":parser.error("Shadow nowcast currently VVTX only")
        observations=load(a.observations)
        for row in data:
            d=row["mos_values"]["physics_mos_v2"]
            d["nowcast_persistence"]=persistence(observations,a.code,a.issue,timestamp(row["forecast_time"],25200).isoformat(),a.max_age_minutes)
    content=json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2)
    with a.output.open("x",encoding="utf-8") as f:f.write(content+"\n")
if __name__=="__main__":main()
