import unittest
from datetime import date
from pathlib import Path
import tempfile
from unittest.mock import patch
import numpy as np
from lean.ciclo06 import eth_audit_matrix as engine
from lean.ciclo06.eth_audit_verifica import reference
from lean.audit05.swing import stamp


class ETHCapacity(unittest.TestCase):
    def test_funded_partial_orders_and_zero_capacity_across_gap(self):
        # First working child is capped at one ETH; its printed volume is 10.
        d=stamp('2024-01-01');clock=d//86400
        raw=np.array([
            [d-60,100,100,100,100,20],
            [d,100,105,98,104,10],
            [d+60,104,105,103,104,20],
            [d+180,104,106,101,105,1000], # missing intervening minute
            [d+86400,105,106,101,105,1000], # marked before fresh liquidity
            [d+86460,105,106,101,105,10],
        ],dtype=float)
        target=np.array([1.,0.]);flow=np.array([0.,500.])
        out=np.zeros((2,12));stats=np.zeros(9)
        with tempfile.TemporaryDirectory() as tmp,patch.object(engine,'CACHE',Path(tmp)):
            fn=engine.executable()
            result=fn(raw,len(raw),target,flow,clock,2,.1,.004,.001,False,60,out,stats)
        self.assertEqual(result,0)
        self.assertEqual(out[0,3],2.)
        self.assertEqual(out[1,3],1.)
        self.assertEqual(int(out[0,9]),2)
        self.assertEqual(int(out[1,9]),3)
        self.assertAlmostEqual(out[-1,6],(104*2+105)*.004)
        self.assertAlmostEqual(out[-1,7],(104*2+105)*.001)
        expected=reference(raw,clock,target,flow,.1,.005,False)
        np.testing.assert_allclose(out[:,[2,3,0,9,5]],expected)

    def test_mark_only_reserve_releases_on_liquidation(self):
        from lean.ciclo06.eth_audit_ledger import rollup
        t=stamp('2024-01-01')
        rows=[(t,100,100,100,100,1000),(t+86400,100,100,100,100,1000)]
        orders=[(t,1,100,9899.5,1),(t+86400,-1,100,9999,0)]
        years,_=rollup(rows,orders,'2024-01-01','2024-01-02',0,.004,.001)
        row=years[0]
        self.assertEqual(row['end_nav'],9999.)
        self.assertEqual(row['end_eth'],0)
        self.assertEqual(row['exchange_fee_usd']+row['combined_spread_slippage_impact_usd'],1)
        self.assertEqual(row['closing_reserve_usd'],0)


if __name__=='__main__':unittest.main()
