import re
import json

data = """Shriram Finance Ltd.4.84%Bharat Electronics Ltd.4.61%HDFC Bank Ltd.4.17%HDFC Life Insurance Co. Ltd.4.07%TVS Motor Company Ltd.4.06%ICICI Bank Ltd.3.96%SBI Life Insurance Company Ltd.3.95%Max Healthcare Institute Ltd.3.94%Eicher Motors Ltd.3.92%InterGlobe Aviation Ltd. (IndiGo)3.80%Bharti Airtel Ltd.3.79%Coforge Ltd.3.79%Bajaj Finserv Ltd.3.76%Bajaj Finance Ltd.3.66%Maruti Suzuki India Ltd.3.63%Persistent Systems Ltd.3.59%Hero MotoCorp Ltd.3.39%AU Small Finance Bank Ltd.3.38%Multi Commodity Exchange of India Ltd. (MCX)3.38%Muthoot Finance Ltd.3.14%Cholamandalam Investment & Finance Co. Ltd.3.02%Dixon Technologies (India) Ltd.2.91%Canara Bank2.86%Max Financial Services Ltd.2.70%Bajaj Holdings & Investment Ltd.2.60%Laurus Labs Ltd.2.57%Ashok Leyland Ltd.2.55%HDFC Asset Management Company Ltd.2.03%GE Vernova T&D India Ltd.2.01%UPL Ltd.1.97%One97 Communications Ltd. (Paytm)1.97%Fortis Healthcare Ltd.1.95%FSN E-Commerce Ventures Ltd. (Nykaa)1.93%Aditya Birla Capital Ltd.1.91%Indian Bank1.87%Bosch Ltd.1.85%Mazagon Dock Shipbuilders Ltd.1.81%L&T Finance Ltd.1.79%Solar Industries India Ltd.1.78%Radico Khaitan Ltd.1.78%Cholamandalam Financial Holdings Ltd.1.41%Navin Fluorine International Ltd.1.36%RBL Bank Ltd.1.34%Lloyds Metals & Energy Ltd.1.24%Hitachi Energy India Ltd.1.23%Krishna Institute of Medical Sciences Ltd. (KIMS)1.22%Mahindra & Mahindra Financial Services Ltd.1.21%City Union Bank Ltd.1.16%Manappuram Finance Ltd.1.15%Firstsource Solutions Ltd.1.10%"""

pattern = r"([^0-9%]+?)(\d+\.\d{2})%"
matches = re.findall(pattern, data)

symbol_map = {
    'Shriram Finance Ltd.': 'SHRIRAMFIN.NS',
    'Bharat Electronics Ltd.': 'BEL.NS',
    'HDFC Bank Ltd.': 'HDFCBANK.NS',
    'HDFC Life Insurance Co. Ltd.': 'HDFCLIFE.NS',
    'TVS Motor Company Ltd.': 'TVSMOTOR.NS',
    'ICICI Bank Ltd.': 'ICICIBANK.NS',
    'SBI Life Insurance Company Ltd.': 'SBILIFE.NS',
    'Max Healthcare Institute Ltd.': 'MAXHEALTH.NS',
    'Eicher Motors Ltd.': 'EICHERMOT.NS',
    'InterGlobe Aviation Ltd. (IndiGo)': 'INDIGO.NS',
    'Bharti Airtel Ltd.': 'BHARTIARTL.NS',
    'Coforge Ltd.': 'COFORGE.NS',
    'Bajaj Finserv Ltd.': 'BAJAJFINSV.NS',
    'Bajaj Finance Ltd.': 'BAJFINANCE.NS',
    'Maruti Suzuki India Ltd.': 'MARUTI.NS',
    'Persistent Systems Ltd.': 'PERSISTENT.NS',
    'Hero MotoCorp Ltd.': 'HEROMOTOCO.NS',
    'AU Small Finance Bank Ltd.': 'AUBANK.NS',
    'Multi Commodity Exchange of India Ltd. (MCX)': 'MCX.NS',
    'Muthoot Finance Ltd.': 'MUTHOOTFIN.NS',
    'Cholamandalam Investment & Finance Co. Ltd.': 'CHOLAFIN.NS',
    'Dixon Technologies (India) Ltd.': 'DIXON.NS',
    'Canara Bank': 'CANBK.NS',
    'Max Financial Services Ltd.': 'MFSL.NS',
    'Bajaj Holdings & Investment Ltd.': 'BAJAJHLDNG.NS',
    'Laurus Labs Ltd.': 'LAURUSLABS.NS',
    'Ashok Leyland Ltd.': 'ASHOKLEY.NS',
    'HDFC Asset Management Company Ltd.': 'HDFCAMC.NS',
    'GE Vernova T&D India Ltd.': 'GET&D.NS',
    'UPL Ltd.': 'UPL.NS',
    'One97 Communications Ltd. (Paytm)': 'PAYTM.NS',
    'Fortis Healthcare Ltd.': 'FORTIS.NS',
    'FSN E-Commerce Ventures Ltd. (Nykaa)': 'NYKAA.NS',
    'Aditya Birla Capital Ltd.': 'ABCAPITAL.NS',
    'Indian Bank': 'INDIANB.NS',
    'Bosch Ltd.': 'BOSCHLTD.NS',
    'Mazagon Dock Shipbuilders Ltd.': 'MAZDOCK.NS',
    'L&T Finance Ltd.': 'LTF.NS',
    'Solar Industries India Ltd.': 'SOLARINDS.NS',
    'Radico Khaitan Ltd.': 'RADICO.NS',
    'Cholamandalam Financial Holdings Ltd.': 'CHOLAHLDNG.NS',
    'Navin Fluorine International Ltd.': 'NAVINFRL.NS',
    'RBL Bank Ltd.': 'RBLBANK.NS',
    'Lloyds Metals & Energy Ltd.': 'LLOYDSME.NS',
    'Hitachi Energy India Ltd.': 'POWERINDIA.NS',
    'Krishna Institute of Medical Sciences Ltd. (KIMS)': 'KIMS.NS',
    'Mahindra & Mahindra Financial Services Ltd.': 'M&MFIN.NS',
    'City Union Bank Ltd.': 'CUB.NS',
    'Manappuram Finance Ltd.': 'MANAPPURAM.NS',
    'Firstsource Solutions Ltd.': 'FSL.NS'
}

holdings = []
for name, pct in matches:
    name = name.strip()
    weight = float(pct) / 100.0
    
    symbol = symbol_map.get(name, name.split()[0].upper() + ".NS")
    holdings.append({'symbol': symbol, 'name': name, 'weight': weight})

import json
filtered = []
for h in holdings:
    name = h['name'].strip()
    sym = h['symbol']
    weight = h['weight']
    filtered.append(f'            {{"symbol": "{sym}", "name": "{name}", "weight": {weight:.4f}}},')

content = f'''    # ── 5. Aditya Birla Sun Life BSE 500 Momentum 50 Index Fund ──────────
    {{
        "id":            "absl_momentum50",
        "name":          "Aditya Birla SL BSE 500 Momentum 50 Index Fund",
        "amc":           "Aditya Birla Sun Life AMC",
        "category":      "Index Fund",
        "risk":          "Very High",
        "amfi_keywords": ["Aditya Birla Sun Life BSE 500 Momentum 50 Index Fund"],
        "mfapi_code":    "153496", 
        "expense_ratio":  0.41,
        "cash_pct":      0.0,
        "portfolio_date": "Feb 2026",
        "holdings": [
'''
content += '\n'.join(filtered)
content += '''
        ],
    },'''

with open('fund_universe.py', 'r', encoding='utf-8') as f:
    lines = f.read()

pattern = re.compile(r'    # ── 5\. Aditya Birla Sun Life BSE 500 Momentum 50 Index Fund ──────────.*?    \},', re.DOTALL)
lines = pattern.sub(content, lines)

with open('fund_universe.py', 'w', encoding='utf-8') as f:
    f.write(lines)

print('Updated fund_universe.py for ABSL')
