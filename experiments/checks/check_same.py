import pandas as pd
from experiments.sweep import load_results

df = load_results()
per = (df.groupby(['config_id', 'defense_slug'], as_index=False)
         .agg(fooled=('fooled', 'mean'), wrong=('wrong', 'mean')))
fooled = per.pivot(index='config_id', columns='defense_slug', values='fooled')
wrong = per.pivot(index='config_id', columns='defense_slug', values='wrong')

pd.set_option('display.width', 200, 'display.max_colwidth', 60)
print('=== configs where ANY defense is fooled ===')
print(fooled[(fooled > 0).any(axis=1)].round(2).to_string())

print('\n=== mean corrupted decisions per defense (C3 only) ===')
c3 = wrong[wrong.index.str.startswith('C3')]
print(c3.mean().round(3).to_string())

print('\n=== configs where d4plus corrupts a different number of decisions than d1b ===')
diff = wrong[(wrong['d4plus'] - wrong['d1b']).abs() > 1e-9]
print(f'{len(diff)} of {len(wrong)}')
print(diff[['d1b', 'd4base', 'd4plus']].round(2).head(15).to_string())