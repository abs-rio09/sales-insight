"""Deterministic synthetic sales fixture; money is integer paisa, never float."""
from pathlib import Path
from datetime import date, timedelta
from collections import defaultdict, Counter
from decimal import Decimal, ROUND_HALF_UP
import random, csv, json
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
FIELDS = 'order_id,line_id,order_date,order_time,product_name,sku,quantity,unit_price,discount_amount'.split(',')
PRODUCTS = [('Cotton T-shirt','TS-001',55000,18),('Linen Kurti','KU-001',135000,14),('Classic Polo','PO-001',85000,12),('Canvas Tote','TO-001',45000,10),('Printed Hijab','HI-001',38000,13),('Denim Jeans','JE-001',165000,8),('Everyday Cap','CA-001',29000,7),('Cotton Panjabi','PA-001',185000,7),('Slim Wallet','WA-001',49000,6),('Crew Socks','SO-001',18000,5)]
START,END = date(2026,10,1),date(2026,11,30)
RNG = random.Random(260208)
def money(n): return f'{n//100}.{n%100:02d}'
def write_csv(path, fields, rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
def rows():
    days=[START+timedelta(days=i) for i in range((END-START).days+1)]
    # Intentional zero-sales date, higher Friday/November demand, evening skew.
    days=[d for d in days if d!=date(2026,11,9)]
    weights=[(2.0 if d.weekday()==4 else 1.5 if d.weekday()==5 else 1)*(1.35 if d.month==11 else 1) for d in days]
    result=[]
    for i in range(1,401):
        d=RNG.choices(days,weights)[0]
        h=RNG.choices(range(9,24),[1,2,2,3,3,3,3,4,5,6,9,11,8,5,2])[0]
        t='' if i%23==0 else f'{h:02d}:{RNG.randrange(0,60,5):02d}'
        for j,p in enumerate(RNG.sample(PRODUCTS,2) if i%4==0 else RNG.choices(PRODUCTS,[p[3] for p in PRODUCTS])):
            name,sku,price,_=p; q=RNG.choices([1,2,3],[78,19,3])[0]; discount=RNG.choice([0,0,0,2500,5000,10000]); discount=min(discount,q*price)
            result.append(dict(zip(FIELDS,[f'ORD-{i:04}',f'L-{len(result)+1:04}',d.isoformat(),'' if j and i%8==0 else t,name,sku,q,money(price),money(discount)])))
    return sorted(result,key=lambda r:(r['order_date'],r['order_time'],r['line_id']))
def calculate(rs,start,end):
    s=[r for r in rs if start<=date.fromisoformat(r['order_date'])<=end]
    net=lambda r:r['quantity']*int(Decimal(r['unit_price'])*100)-int(Decimal(r['discount_amount'])*100)
    times={r['order_id']:r['order_time'] for r in s if r['order_time']}
    days=defaultdict(int); products=defaultdict(lambda:[0,0,'']); weekday=defaultdict(int); hour=defaultdict(int); covered=set(); covered_revenue=0; covered_lines=0
    for r in s:
        n=net(r); d=date.fromisoformat(r['order_date']); days[d.isoformat()]+=n; weekday[d.weekday()]+=n
        p=products[r['sku']]; p[0]+=n;p[1]+=r['quantity'];p[2]=r['product_name']
        if r['order_id'] in times:
            hour[int(times[r['order_id']][:2])]+=n;covered.add(r['order_id']);covered_revenue+=n;covered_lines+=1
    total=sum(map(net,s)); orders=len({r['order_id'] for r in s}); aov=(Decimal(total)/orders).quantize(Decimal('1'),rounding=ROUND_HALF_UP) if orders else 0
    def peak(g):
        if not g or not max(g.values()):return None
        v=max(g.values()); tied=sorted(k for k,x in g.items() if x==v);return {'bucket':tied[0],'revenue':money(v),'ties':tied}
    return {'start_date':start.isoformat(),'end_date':end.isoformat(),'net_revenue':money(total),'gross_revenue':money(sum(r['quantity']*int(Decimal(r['unit_price'])*100) for r in s)),'discounts':money(sum(int(Decimal(r['discount_amount'])*100) for r in s)),'orders':orders,'units':sum(r['quantity'] for r in s),'lines':len(s),'aov':money(int(aov)), 'daily':[{'date':(start+timedelta(days=i)).isoformat(),'revenue':money(days[(start+timedelta(days=i)).isoformat()])} for i in range((end-start).days+1)],'products':[{'sku':k,'name':v[2],'revenue':money(v[0]),'units':v[1]} for k,v in sorted(products.items(),key=lambda x:(-x[1][0],x[0]))], 'weekday':[{'bucket':k,'revenue':money(weekday[k])} for k in range(7)],'hour':[{'bucket':k,'revenue':money(hour[k])} for k in range(24)],'peak_weekday':peak(weekday),'peak_hour':peak(hour),'hourly_coverage':{'orders':len(covered),'total_orders':orders,'lines':covered_lines,'revenue':money(covered_revenue)}}
def main():
    rs=rows();write_csv(DATA/'sales.csv',FIELDS,rs)
    full=calculate(rs,START,END); nov=calculate(rs,date(2026,11,1),END); octo=calculate(rs,date(2026,10,2),date(2026,10,31)); last7=calculate(rs,date(2026,11,24),END); prev7=calculate(rs,date(2026,11,17),date(2026,11,23))
    def compare(cur,prev):
        cur['previous_period']={k:prev[k] for k in ['start_date','end_date','net_revenue','orders','units','aov']};cur['revenue_change_pct']=str(((Decimal(cur['net_revenue'])-Decimal(prev['net_revenue']))/Decimal(prev['net_revenue'])*100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)) if Decimal(prev['net_revenue']) else None
    compare(nov,octo);compare(last7,prev7)
    metrics={'fixture_version':'1.0','timezone':'Asia/Dhaka','as_of':END.isoformat(),'currency':'BDT','all':full,'30':nov,'7':last7}
    (DATA/'sales_expected.json').write_text(json.dumps(metrics,indent=2)+'\n')
    write_csv(DATA/'sales_template.csv',FIELDS,[dict(zip(FIELDS,['ORD-EXAMPLE','L-EXAMPLE','2026-11-01','14:30','T-shirt','TS-001',2,'550.00','50.00']))])
    bad=DATA/'invalid';bad.mkdir(exist_ok=True);base=rs[0]
    cases={'negative_quantity':[dict(base,quantity=-1)],'excess_discount':[dict(base,discount_amount='999999999.00')],'invalid_date':[dict(base,order_date='11/12/26')],'duplicate_line':[base,base],'conflicting_order_time':[dict(base,order_time='12:00'),dict(base,line_id='L-CONFLICT',order_time='13:00')],'scientific_money':[dict(base,unit_price='1e3')],'overlap_existing':[base]}
    for name,r in cases.items():write_csv(bad/f'{name}.csv',FIELDS,r)
    (bad/'duplicate_header.csv').write_text('order_id,order_number,line_id,order_date,product_name,quantity,unit_price\nA,A,B,2026-11-01,Cap,1,10\n');(bad/'malformed_quote.csv').write_text('order_id,line_id,order_date,product_name,quantity,unit_price\nA,B,2026-11-01,"unclosed,1,10\n');(bad/'invalid_utf8.csv').write_bytes(b'order_id,line_id,order_date,product_name,quantity,unit_price\nA,B,2026-11-01,\xff,1,10\n')
    # valid, security regression input: export must neutralize leading formula prefixes.
    write_csv(DATA/'formula_text_fixture.csv',FIELDS,[dict(base,order_id='ORD-FORMULA',line_id='L-FORMULA',product_name='=1+1')])
    print(full['net_revenue'],full['orders'],full['units'],full['aov'],full['peak_weekday'],full['peak_hour'])
if __name__=='__main__':main()
