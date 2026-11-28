"""Convert normalized H1 quotes into a named, strictly typed NumPy grid."""
import csv
from datetime import datetime
import gzip
from pathlib import Path
import sys
import numpy as np


def convert(source, dest):
    with gzip.open(source,"rt") as f:
        reader=csv.DictReader(f)
        data={k:[] for k in reader.fieldnames}
        for row in reader:
            for k,v in row.items():
                if k in ("time","first_tick_utc","last_tick_utc"):
                    data[k].append(datetime.fromisoformat(v).timestamp())
                elif k in ("ticks","minutes_present","minutes_rejected"):
                    data[k].append(int(v))
                else:
                    data[k].append(float(v))
    if not data["time"]: raise ValueError("Empty grid")
    data={k:np.asarray(v,dtype="i8" if k in ("time","ticks","minutes_present","minutes_rejected") else "f8")
          for k,v in data.items()}
    if not (np.all(np.diff(data["time"])>0) and np.all(data["time"]<=data["first_tick_utc"])
           and np.all(data["last_tick_utc"]<data["time"]+3600)): raise ValueError("Time ordering")
    np.savez_compressed(dest,**data)


if __name__=="__main__":
    convert(Path(sys.argv[1]),Path(sys.argv[2]))
