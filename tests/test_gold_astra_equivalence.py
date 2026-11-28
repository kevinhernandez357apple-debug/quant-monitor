import copy
import unittest

try:
    import numpy
except ImportError as error:
    raise unittest.SkipTest("Richiesto Python con NumPy") from error

from lean.gold.astra_equivalence import compare_signatures, TAGS, ROLES


class EquivalenceFields(unittest.TestCase):
    def test_funding_or_valuation_difference_blocks_equivalence(self):
        base={tag:dict(accounts={role:dict(funding="f",daily_nav_flow_units="n",order_metadata="m")
                                 for role in ROLES}) for tag in TAGS}
        different=copy.deepcopy(base)
        different["adverse-0"]["accounts"]["strategy"]["funding"]="changed"
        different["neutral-500"]["accounts"]["pac"]["daily_nav_flow_units"]="different"
        different["base-0"]["accounts"]["strategy"]["order_metadata"]="new label"
        economic,metadata=compare_signatures(base,different)
        self.assertEqual(economic,[["adverse-0","strategy","funding"],["neutral-500","pac","daily_nav_flow_units"]])
        self.assertEqual(metadata,[["base-0","strategy","order_metadata"]])
        self.assertEqual(compare_signatures(base,base),([],[]))
