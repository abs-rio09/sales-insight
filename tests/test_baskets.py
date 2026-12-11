import json,random
from pathlib import Path
from fractions import Fraction
import pytest
from mining.baskets import apriori,fp_growth,brute_force,association_rules,transactions
ROOT=Path(__file__).resolve().parents[1]
@pytest.mark.parametrize('seed',range(15))
def test_random_parity(seed):
    rng=random.Random(seed); rows=[rng.sample(list('ABCDE'),rng.randint(1,5)) for _ in range(25)]
    for threshold in (1,3,10,26):
        expected=brute_force(rows,threshold,3)
        assert apriori(rows,threshold,3)==fp_growth(rows,threshold,3)==expected
@pytest.mark.parametrize('algorithm',[apriori,fp_growth])
def test_boundaries(algorithm):
    assert algorithm([],1)=={}
    assert algorithm([['A','A','B'],['A']],1)=={('A',):2,('B',):1,('A','B'):1}
    for args in [([[]],1,3),([['A']],0,3),([['A']],1,4),([list(map(str,range(21)))],1,3)]:
        with pytest.raises(ValueError): algorithm(*args)
def test_known_rule():
    rows=[['A','B'],['A','B'],['A'],['C']]; rules=association_rules(apriori(rows,1),4,Fraction(0),Fraction(0))
    r=next(r for r in rules if r['antecedent']==['A'] and r['consequent']==['B'])
    assert r['support']==.5 and r['confidence']==2/3 and r['lift']==4/3
    assert association_rules({},0)==[]
def test_golden_fixture():
    rows=transactions(ROOT/'data/market_baskets.csv'); golden=json.loads((ROOT/'data/market_basket_expected.json').read_text())
    assert len(rows)==golden['orders']==600
    expected={tuple(r['items']):r['count'] for r in golden['itemsets']}
    assert apriori(rows,30)==fp_growth(rows,30)==brute_force(rows,30)==expected
    assert association_rules(expected,len(rows))==golden['rules']

def test_fixture_contract_and_abc():
    import csv
    from decimal import Decimal
    from collections import defaultdict
    with (ROOT/'data/market_baskets.csv').open(encoding='utf-8',newline='') as f:
        rows=list(csv.DictReader(f))
    golden=json.loads((ROOT/'data/market_basket_expected.json').read_text())
    assert len(rows)==golden['lines']==1113
    assert len({r['line_id'] for r in rows})==len(rows)
    orders=defaultdict(set); products=defaultdict(set); revenue=defaultdict(Decimal)
    for r in rows:
        orders[r['order_id']].add((r['order_date'],r['order_time']))
        products[r['order_id']].add(r['sku'])
        amount=Decimal(r['unit_price'])*int(r['quantity'])-Decimal(r['discount_amount'])
        assert amount>=0 and int(r['quantity'])>0
        revenue[r['sku']]+=amount
    assert all(len(v)==1 for v in orders.values())
    assert sum(len(v)>1 for v in products.values())==golden['multi_product_orders']==392
    total=sum(revenue.values()); assert total==Decimal(golden['net_revenue'])
    acc=Decimal(0)
    for row,(sku,amount) in zip(golden['abc'], sorted(revenue.items(),key=lambda x:(-x[1],x[0])),strict=True):
        assert row['sku']==sku and Decimal(row['revenue'])==amount
        expected='A' if acc/total<Decimal('.8') else 'B' if acc/total<Decimal('.95') else 'C'
        assert row['category']==expected
        acc+=amount
        assert row['cumulative_share']==float(acc/total)
