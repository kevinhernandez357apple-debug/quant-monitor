import unittest

from lean.gold.review_347 import decision


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tags=('base-500','base-0','adverse-500','neutral-500')
        self.parent={t:dict(dd=.34,annual_won=8,worst_pp=-10.,execution_cost=100.) for t in self.tags}
        self.child={t:dict(v) for t,v in self.parent.items()}
        self.child['base-500'].update(dd=.35,worst_pp=-9.,execution_cost=110.01)
        for t in ('adverse-500','neutral-500'):
            self.child[t]['worst_pp']=-11.

    def test_thresholds_are_inclusive_and_use_the_declared_arms(self):
        self.assertTrue(decision(self.child,self.parent)['passed'])
        self.child['adverse-500']['dd']=.5
        self.child['neutral-500']['execution_cost']=700
        self.assertTrue(decision(self.child,self.parent)['passed'])

    def test_each_criterion_can_reject_an_otherwise_eligible_configuration(self):
        for tag,key,value,flag in (
            ('base-500','dd',.35001,'dd_base-500'),('base-0','dd',.36,'dd_base-0'),
            ('base-500','annual_won',7,'wins_base-500'),('base-0','annual_won',7,'wins_base-0'),
            ('base-500','worst_pp',-9.01,'worst_base_500'),
            ('adverse-500','worst_pp',-11.01,'worst_adverse-500'),
            ('neutral-500','worst_pp',-11.01,'worst_neutral-500'),
            ('base-500','execution_cost',110.011,'friction_base_500')):
            with self.subTest(flag=flag):
                alt={t:dict(v) for t,v in self.child.items()}
                alt[tag][key]=value
                self.assertEqual([flag],decision(alt,self.parent)['failed'])


if __name__=='__main__':
    unittest.main()
