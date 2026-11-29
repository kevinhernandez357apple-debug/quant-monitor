from datetime import date
import unittest

from lean.ciclo06.scalp import amounts, fixed_chain, replay


class AttributionTest(unittest.TestCase):
    def event(self, side):
        return dict(signal=10, entry=20, exit=30, direction=side, reason='clock',
                    mid_in=2000., mid_out=2010., entry_spread=.2, exit_spread=.4,
                    entry_quote=2000.+side*.2, exit_quote=2010.-side*.4)

    def test_midpoint_pnl_with_both_directions(self):
        for direction in (1,-1):
            vals,error=amounts(self.event(direction),2,'XAUUSD','base')
            self.assertAlmostEqual(vals['gross_mid'],direction*20.)
            self.assertAlmostEqual(vals['spread'],1.2)
            self.assertAlmostEqual(vals['fees'],.2)
            self.assertAlmostEqual(vals['slippage'],.2)
            self.assertLess(error,1.e-10)
            self.assertAlmostEqual(vals['net'],direction*20.-1.6)

    def test_fixed_counterfactual_with_disappearing_order(self):
        day=date(2024,1,2)
        data={str(day):self.event(1)}
        base=replay(data,'XAUUSD','base',0,day,day)
        missing=replay({},'XAUUSD','stress',0,day,day)
        paths={('BO5','base'): data,('BO5','lag3'):{},('BO5','stress'):{}}
        outcome=fixed_chain(base,missing,paths,'XAUUSD','BO5')
        self.assertEqual(outcome['base_only_dates'],1)
        self.assertEqual(outcome['base_positions_without_counterfactual_fill']['three_second_base_bracket'],1)
        self.assertAlmostEqual(sum(outcome['deltas'].values()),10000-base['final'])
