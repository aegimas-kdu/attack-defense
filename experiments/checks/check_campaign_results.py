# experiments/checks/check_campaign_results.py   usage: python -m experiments.checks.check_campaign_results
import pandas as pd
from experiments.campaign import load_campaigns

pd.set_option('display.width', 250, 'display.max_columns', 30, 'display.max_colwidth', 60)
df = load_campaigns()
df['col'] = df['defense_slug'] + '@' + df['audit_rate'].astype(str)
first, late = df[df.request_no <= 5], df[df.request_no > 20]

for title, part in (('requests 1-5', first), ('requests 21-30', late)):
    print(f'=== mean corrupted decisions per request, {title} ===')
    print(part.pivot_table(index='target', columns='col', values='wrong', aggfunc='mean').round(2).to_string())
    print()

print('=== honest agents quarantined (max over all rows; must be 0) ===')
print(df.groupby('col')['honest_quarantined'].max().to_string())
print('\n=== clean tools flagged (mean, requests 21-30) ===')
print(late.groupby('col')['clean_tools_flagged'].mean().round(2).to_string())