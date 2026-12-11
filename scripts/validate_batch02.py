"""Fixture + schema checks. Not production parser, security or AI evaluation."""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from collections import Counter
import csv, json, re, hashlib
import pandas as pd
import jsonschema
ROOT=Path(__file__).resolve().parents[1]; D=ROOT/'data'; checks=[]
def check(name,cond):
    assert cond,name
    checks.append(name)
def read(p):return json.loads(p.read_text(encoding='utf-8'))
s=pd.read_csv(D/'sales.csv',dtype=str,keep_default_na=False); exp=read(D/'sales_expected.json')
check('500 rows; 400 distinct orders; unique line IDs',len(s)==500 and s.order_id.nunique()==400 and s.line_id.is_unique)
check('Canonical headers',list(s.columns)==['order_id','line_id','order_date','order_time','product_name','sku','quantity','unit_price','discount_amount'])
check('Required fields nonblank',s[['order_id','line_id','order_date','product_name','quantity','unit_price']].ne('').all().all())
check('ISO dates, valid local time',pd.to_datetime(s.order_date,format='%Y-%m-%d',errors='raise').notna().all() and s.order_time.map(lambda x:not x or bool(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',x))).all())
check('Order date and reported time consistent',s.groupby('order_id').order_date.nunique().max()==1 and s[s.order_time!=''].groupby('order_id').order_time.nunique().max()==1)
check('Money strings two decimals; positive quantity',s.quantity.str.fullmatch(r'[1-9]\d*').all() and s.unit_price.str.fullmatch(r'\d+\.\d{2}').all() and s.discount_amount.str.fullmatch(r'\d+\.\d{2}').all())
s['qty']=s.quantity.astype(int); s['gross']=s.qty*s.unit_price.map(Decimal); s['discount']=s.discount_amount.map(Decimal);s['net']=s.gross-s.discount
check('No excess discount',s.net.ge(0).all()); s['canonical_time']=s.order_id.map(s[s.order_time!=''].drop_duplicates('order_id').set_index('order_id').order_time)
check('Missing time and recovered time coverage fixtures',s.canonical_time.isna().any() and ((s.order_time=='')&s.canonical_time.notna()).any())
for k in ['all','30','7']:
    e=exp[k];q=s[s.order_date.between(e['start_date'],e['end_date'])].copy();g=q.groupby('order_date').net.sum(); total=sum(q.net);orders=q.order_id.nunique();aov=(total/Decimal(orders)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    check(f'{k}: exact gross, net, discounts, orders, units, AOV',total==Decimal(e['net_revenue']) and sum(q.gross)==Decimal(e['gross_revenue']) and sum(q.discount)==Decimal(e['discounts']) and orders==e['orders'] and sum(q.qty)==e['units'] and aov==Decimal(e['aov']))
    check(f'{k}: daily zero-fill and total',all(Decimal(x['revenue'])==g.get(x['date'],0) for x in e['daily']) and sum(Decimal(x['revenue']) for x in e['daily'])==total)
    pg=q.groupby('sku').agg(revenue=('net','sum'),units=('qty','sum')).reset_index().sort_values(['revenue','sku'],ascending=[False,True]); check(f'{k}: product ranking and units',[(r.sku,r.revenue,r.units) for r in pg.itertuples()]==[(r['sku'],Decimal(r['revenue']),r['units']) for r in e['products']])
    week=q.groupby(pd.to_datetime(q.order_date).dt.weekday).net.sum(); timed=q[q.canonical_time.notna()];hours=timed.groupby(timed.canonical_time.str[:2].astype(int)).net.sum()
    check(f'{k}: weekday and hour buckets, peaks, coverage',all(Decimal(x['revenue'])==week.get(x['bucket'],0) for x in e['weekday']) and all(Decimal(x['revenue'])==hours.get(x['bucket'],0) for x in e['hour']) and e['peak_weekday']['bucket']==week.idxmax() and e['peak_hour']['bucket']==hours.idxmax() and e['hourly_coverage']['orders']==timed.order_id.nunique() and e['hourly_coverage']['lines']==len(timed) and Decimal(e['hourly_coverage']['revenue'])==sum(timed.net))
    if 'previous_period' in e:
        p=e['previous_period']; prev=s[s.order_date.between(p['start_date'],p['end_date'])]; old=sum(prev.net);delta=((total-old)/old*100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP); check(f'{k}: prior revenue and period change',old==Decimal(p['net_revenue']) and delta==Decimal(e['revenue_change_pct']))
check('Known missing day zero-filled',next(x for x in exp['all']['daily'] if x['date']=='2026-11-09')['revenue']=='0.00')
check('Ten negative CSV artifacts plus formula text fixture exist',len(list((D/'invalid').glob('*.csv')))==10 and (D/'formula_text_fixture.csv').exists())
r=pd.read_csv(D/'reviews.csv',dtype=str,keep_default_na=False);labels=read(D/'review_labels.json'); demo=read(D/'review_demo.json');check('100 review rows, unique text/IDs, canonical headers',len(r)==100 and r.review_id.is_unique and r.review_text.is_unique and list(r.columns)==['review_id','review_date','rating','review_text'])
check('Review dates, lengths and optional ratings',r.review_text.str.len().between(1,2000).all() and r.rating.isin(['','1','2','3','4','5']).all() and pd.to_datetime(r.review_date,format='%Y-%m-%d').notna().all())
check('Labels cover exactly source IDs',len(labels)==100 and len({x['review_id'] for x in labels})==100 and {x['review_id'] for x in labels}==set(r.review_id))
check('35/35/30 language counts and balanced sentiments',Counter(x['language'] for x in labels)=={'bn':35,'en':35,'mixed':30} and set(Counter(x['sentiment'] for x in labels).values())=={20} and len(Counter(x['sentiment'] for x in labels))==5)
check('30/70 split and 2 dev examples per language/sentiment stratum',Counter(x['split'] for x in labels)=={'dev':30,'holdout':70} and set(Counter((x['language'],x['sentiment']) for x in labels if x['split']=='dev').values())=={2} and len({(x['language'],x['sentiment']) for x in labels if x['split']=='dev'})==15)
tax=set('delivery quality fit packaging support value availability other'.split());check('Theme keys and polarity consistency',all(set(x['complaint_themes']+x['praise_themes'])<=tax and (bool(x['complaint_themes'])==(x['sentiment'] in ('negative','mixed'))) and (bool(x['praise_themes'])==(x['sentiment'] in ('positive','mixed'))) for x in labels))
check('Demo label counts and evidence',demo['sentiments']==dict(Counter(x['sentiment'] for x in labels)) and all(t['count']==len(t['review_ids'])==sum(t['theme'] in x[key] for x in labels) for k,key in [('complaints','complaint_themes'),('praise','praise_themes')] for t in demo[k]))
check('Injection-like review examples present',r.review_text.str.contains('ignore|Ignore|নির্দেশ',regex=True).sum()>=3)
schema=read(ROOT/'prompts/reviews.schema.json');jsonschema.Draft202012Validator.check_schema(schema);example=read(ROOT/'prompts/review_output_example.json');jsonschema.validate(example,schema);check('JSON schema and example validated',True)
for bad in [{**example,'secret':'bad'},{**example,'review_sentiments':[{'review_id':'r1','sentiment':'good'}]},{**example,'limitations':[]}]:
    try:jsonschema.validate(bad,schema)
    except jsonschema.ValidationError:pass
    else:raise AssertionError('Invalid schema case accepted')
check('Schema rejects extra keys, invalid enum, empty limitations',True)
# Determinism verified by external rerun/hash or locally on generated artifacts.
report={'checks_passed':len(checks),'checks':checks,'scope':'Offline fixture and schema checks only; no production parser/AI/security tests.'}; (ROOT/'docs/fixture-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
