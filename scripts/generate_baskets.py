"""Generate a repeatable fictional sales fixture with planted bundles."""
import csv,json,random
from pathlib import Path
from datetime import date,timedelta
from decimal import Decimal
from collections import defaultdict
from time import perf_counter
from mining.baskets import transactions,apriori,fp_growth,brute_force,association_rules
ROOT=Path(__file__).resolve().parents[1]
CATALOG={'PN-001':('Cotton Panjabi',1450),'SD-001':('Sandals',800),'KU-001':('Linen Kurti',1200),'HI-001':('Printed Hijab',380),'JE-001':('Denim Jeans',1250),'TS-001':('Cotton T-shirt',550),'BG-001':('Canvas Bag',450),'CP-001':('Cap',250),'SO-001':('Socks',150),'SC-001':('Scarf',350)}
def generate():
    rng=random.Random(20261208); rows=[]
    for i in range(600):
        r=rng.random()
        if r<.20: items={'PN-001','SD-001'}
        elif r<.36: items={'KU-001','HI-001'}
        elif r<.50: items={'JE-001','TS-001'}
        else: items={rng.choice(list(CATALOG))}
        if rng.random()<.30: items.add(rng.choice(list(CATALOG)))
        if rng.random()<.12: items.add(rng.choice(list(CATALOG)))
        d=date(2026,10,1)+timedelta(days=rng.randrange(61)); hour=f'{rng.randrange(10,22):02}:{rng.randrange(60):02}'
        for sku in sorted(items):
            name,price=CATALOG[sku]; qty=rng.choices([1,2,3],[85,13,2])[0]; discount=rng.choice([0,0,0,50])
            rows.append([f'MB-{i+1:04}',f'MBL-{len(rows)+1:05}',str(d),hour,name,sku,qty,f'{price}.00',f'{discount}.00'])
    path=ROOT/'data/market_baskets.csv'
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f); w.writerow('order_id,line_id,order_date,order_time,product_name,sku,quantity,unit_price,discount_amount'.split(',')); w.writerows(rows)
    baskets=transactions(path); times={}; outputs=[]
    for fn in (apriori,fp_growth,brute_force):
        start=perf_counter(); outputs.append(fn(baskets,30,3)); times[fn.__name__]=round((perf_counter()-start)*1000,3)
    assert outputs[0]==outputs[1]==outputs[2]
    rules=association_rules(outputs[0],len(baskets)); assert any(r['antecedent']==['PN-001'] and r['consequent']==['SD-001'] for r in rules)
    revenue=defaultdict(Decimal)
    for row in rows: revenue[row[5]]+=Decimal(row[7])*row[6]-Decimal(row[8])
    total=sum(revenue.values()); cumulative=Decimal(0); abc=[]
    for sku,value in sorted(revenue.items(),key=lambda x:(-x[1],x[0])):
        category='A' if cumulative<total*Decimal('.8') else 'B' if cumulative<total*Decimal('.95') else 'C'
        cumulative+=value; abc.append(dict(sku=sku,name=CATALOG[sku][0],revenue=str(value),cumulative_share=float(cumulative/total),category=category))
    result=dict(synthetic=True,orders=len(baskets),lines=len(rows),multi_product_orders=sum(len(b)>1 for b in baskets),min_count=30,max_itemset_size=3,min_confidence=.4,min_lift=1.2,itemsets=[dict(items=list(k),count=v) for k,v in sorted(outputs[0].items())],rules=rules,catalog={k:v[0] for k,v in CATALOG.items()},abc=abc,net_revenue=str(total))
    (ROOT/'data/market_basket_expected.json').write_text(json.dumps(result,indent=2)+'\n'); (ROOT/'docs/mining-timings.json').write_text(json.dumps(times,indent=2)+'\n')
    print('Orders',len(baskets),'lines',len(rows),'multi',result['multi_product_orders'],'itemsets',len(outputs[0]),'rules',len(rules),'net',total,'ms',times)
if __name__=='__main__': generate()
