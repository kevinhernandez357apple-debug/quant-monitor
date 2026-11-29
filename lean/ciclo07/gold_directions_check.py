"""Separate chronological account reconstruction of the 512 buy-only portfolios."""
from .gold_accounts import calendar_for, path_groups
from .gold_check import replay_book
from .gold_data import save
from .gold_directions import PUBLIC, PRIVATE, load


def main():
    answers=[]
    for r in load(PUBLIC/'accounts.json.gz'):
        cal=calendar_for(r['venue'],r['start'],r['end'])
        rule=r['rule'].split()[0]
        available=path_groups(r['venue'],r['cost'])[rule]
        buy={d:[row for row in values if row[2]==1] for d,values in available.items()}
        nav,ledger,funding=replay_book(cal,buy,r['initial'],r['monthly'],r['cost'])
        original=load(PRIVATE/(r['id']+'.json.gz'))
        if ledger!=[(x[1],x[4]) for x in original] or any(x[3]!=1 for x in original):
            raise ValueError(('Entry/sizing mismatch',r['id']))
        diff=abs(nav[-1]-r['final'])
        carry=abs(funding-r['financing'])
        if max(diff,carry)>1e-6:raise ValueError(('NAV/carry mismatch',r['id']))
        answers.append(dict(id=r['id'],entries=len(ledger),nav_delta_usd=diff,financing_delta_usd=carry))
    save(PUBLIC/'verifica.json',dict(cases=len(answers),matched_entries=sum(r['entries'] for r in answers),
        max_nav_delta_usd=max(r['nav_delta_usd'] for r in answers),max_financing_delta_usd=max(r['financing_delta_usd'] for r in answers),
        basis='Alternative event stream sized from chronological free cash. Shared original price paths, margin/lot/fees, regime, rolls and dates. No entry quantity supplied by primary wallet. Original tick ordering already verified in parent study.',
        checks=answers))


if __name__=='__main__':
    main()
