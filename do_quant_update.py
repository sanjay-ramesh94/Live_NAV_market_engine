import json
import re

with open('out.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

holdings = data['holdings']
filtered = []
for h in holdings:
    name = h['name'].strip()
    if name == ')' or name == '' or '%' in name:
        continue
    sym = h['symbol']
    if sym == 'DIGITIDE.NS': sym = 'DIGITIDE.BO' # Probably BSE
    weight = h['weight']
    
    # filter out cash items that somehow passed
    if "Gilt Fund" in name or "Treasury Bill" in name or "TREPS" in name:
        continue
        
    filtered.append(f'            {{"symbol": "{sym}", "name": "{name}", "weight": {weight:.4f}}},')

content = f'''    # ── 4. Quant Small Cap Fund ──────────────────────────────────────────
    {{
        "id":            "quant_smallcap",
        "name":          "Quant Small Cap Fund",
        "amc":           "Quant Mutual Fund",
        "category":      "Small Cap",
        "risk":          "Very High",
        "amfi_keywords": ["Quant Small Cap Fund"],
        "mfapi_code":    "120828", 
        "expense_ratio":  0.64,
        "cash_pct":      0.0495,
        "portfolio_date": "Feb 2026",
        "holdings": [
'''
content += '\n'.join(filtered)
content += '''
        ],
    },'''

with open('fund_universe.py', 'r', encoding='utf-8') as f:
    lines = f.read()

pattern = re.compile(r'    # ── 4\. Quant Small Cap Fund ──────────────────────────────────────────.*?    \},', re.DOTALL)
lines = pattern.sub(content, lines)

with open('fund_universe.py', 'w', encoding='utf-8') as f:
    f.write(lines)

print('Updated fund_universe.py')
