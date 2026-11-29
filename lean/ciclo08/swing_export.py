"""Normalize NumPy scalars at the serialization boundary; frozen accounts are unchanged."""
import sys
import numpy as np
from lean.ciclo08 import swing_run
from lean.multi03.core import save as write_json

def native(item):
    if isinstance(item,np.generic): return item.item()
    if isinstance(item,dict): return {k:native(v) for k,v in item.items()}
    if isinstance(item,list): return [native(v) for v in item]
    return item

def save(path,payload): write_json(path,native(payload))

if __name__=='__main__':
    swing_run.save=save
    name,=sys.argv[1:]
    if name=='join':swing_run.join()
    elif name in ('BTC','ETH','GOLD_ETC'):swing_run.run(name)
    else:raise ValueError(name)
