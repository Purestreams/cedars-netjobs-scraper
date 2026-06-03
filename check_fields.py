import json
from collections import Counter

data = json.load(open('job_descriptions.json', 'r', encoding='utf-8'))

# Check STEM field values
stem_vals = Counter()
for j in data:
    f = j.get('fields', {})
    stem = f.get('STEM', f.get('stem', 'N/A'))
    stem_vals[stem] += 1
print('STEM field values:')
for v, c in stem_vals.most_common():
    print(f'  {c}x {v}')

# Check Others jobs
print('\nOthers jobs:')
for j in data:
    nature = j.get('fields', {}).get('Job Nature', '')
    if 'Others' in nature:
        jid = j.get('job_id', 'N/A')
        title = j.get('fields', {}).get('Position Offered', 'N/A')
        print(f'  {jid}: {title} | {nature}')
