import re
import json

data = """HDFC Bank Ltd.	8.80%	Marico Ltd.	0.74%
ICICI Bank Ltd.	6.17%	Mahindra & Mahindra Ltd.	0.74%
Bharti Airtel Ltd.	4.15%	VA Tech Wabag Ltd.	0.69%
Infosys Ltd.	3.98%	Tech Mahindra Ltd.	0.69%
State Bank of India	3.76%	PTC India Ltd.	0.69%
Larsen & Toubro Ltd.	3.61%	JK Tyre & Industries Ltd.	0.69%
Reliance Industries Ltd.	3.36%	PVR INOX Ltd.	0.58%
ITC Ltd.	2.39%	Hindustan Zinc Ltd.	0.58%
Titan Co Ltd.	2.14%	Laurus Labs Ltd.	0.56%
HCL Technologies Ltd.	2.00%	Sharda Cropchem Ltd.	0.51%
Vedanta Ltd.	1.98%	Mangalore Refinery (MRPL)	0.49%
Adani Ports & SEZ	1.88%	Jubilant Pharmova Ltd.	0.47%
HDFC Asset Management	1.79%	Jindal Steel Ltd.	0.43%
TVS Motor Co Ltd.	1.72%	Pfizer Ltd.	0.42%
Hero MotoCorp Ltd.	1.71%	Dr. Lal PathLabs Ltd.	0.40%
Max Financial Services	1.71%	Yes Bank Ltd.	0.40%
Bharat Petroleum (BPCL)	1.69%	City Union Bank Ltd.	0.37%
Britannia Industries	1.61%	Ather Energy Ltd.	0.36%
Cummins India Ltd.	1.59%	V-Mart Retail Ltd.	0.36%
LIC of India	1.52%	Tata Consultancy Services	0.35%
TREPS (Cash)	1.50%	Fortis Healthcare Ltd.	0.32%
Tata Steel Ltd.	1.37%	GMM Pfaudler Ltd.	0.32%
InterGlobe Aviation	1.34%	Brainbees (FirstCry)	0.31%
Indian Bank	1.32%	Natco Pharma Ltd.	0.31%
Radico Khaitan Ltd.	1.30%	CESC Ltd.	0.31%
Navin Fluorine Intl	1.25%	Avanti Feeds Ltd.	0.30%
Mphasis Ltd.	1.18%	Wipro Ltd.	0.27%
Polycab India Ltd.	1.12%	National Aluminium (NALCO)	0.27%
Indian Oil Corp (IOCL)	1.10%	Canara Bank	0.26%
MCX India Ltd.	1.08%	Ahluwalia Contracts	0.26%
Lupin Ltd.	1.07%	Motilal Oswal Financial	0.25%
Shree Cement Ltd.	1.02%	Kajaria Ceramics Ltd.	0.24%
Eternal Ltd.	1.01%	BSE Ltd.	0.22%
Hindustan Aeronautics	0.97%	Coforge Ltd.	0.22%
Apollo Tyres Ltd.	0.94%	FIEM Industries Ltd.	0.22%
E.I.D. Parry India Ltd.	0.90%	Aditya Birla Sun Life AMC	0.21%
Hindustan Petroleum	0.88%	Indraprastha Gas (IGL)	0.21%
Karur Vysya Bank Ltd.	0.86%	ONGC Ltd.	0.20%
JSW Steel Ltd.	0.83%	Cyient Ltd.	0.20%
The Federal Bank Ltd.	0.82%	KRBL Ltd.	0.20%
Vishal Mega Mart Ltd.	0.82%	Lodha Developers (Macrotech)	0.18%
UCO Bank	0.18%	Bharat Electronics (BEL)	0.17%
Thyrocare Technologies	0.17%	Shriram Pistons & Rings	0.17%
Shriram Finance Ltd.	0.16%	Route Mobile Ltd.	0.16%
Nuvoco Vistas Corp	0.15%	UPL Ltd.	0.15%
Abbott India Ltd.	0.15%	Rashtriya Chemicals (RCF)	0.14%
Adani Energy Solutions	0.14%	JM Financial Ltd.	0.14%
Tejas Networks Ltd.	0.13%	UTI Asset Management	0.13%
Schaeffler India Ltd.	0.13%	IndiaMART InterMESH	0.12%
CCL Products India	0.12%	Chennai Petroleum (CPCL)	0.12%
Kalpataru Projects	0.11%	IRFC Ltd.	0.11%
JK Cement Ltd.	0.10%	Siemens Energy India	0.10%
Sun Pharma Industries	0.10%	Mahanagar Gas (MGL)	0.10%
Castrol India Ltd.	0.09%	Patel Engineering Ltd.	0.09%
Escorts Kubota Ltd.	0.09%	Allcargo Global Ltd.	0.08%
Advanced Enzyme Tech	0.08%	eClerx Services Ltd.	0.08%
Kotak Mahindra Bank	0.06%	Raymond Lifestyle Ltd.	0.05%
Dodla Dairy Ltd.	0.05%	Godrej Agrovet Ltd.	0.05%
New India Assurance	0.05%	TVS Supply Chain	0.05%
Allcargo Logistics Ltd.	0.04%	RattanIndia Enterprises	0.04%
Bajaj Holdings	0.04%	Embassy Developments	0.04%
Go Digit Insurance	0.04%	Gulf Oil Lubricants	0.04%"""

symbol_map = {
    'HDFC Bank Ltd.': 'HDFCBANK.NS',
    'ICICI Bank Ltd.': 'ICICIBANK.NS',
    'Bharti Airtel Ltd.': 'BHARTIARTL.NS',
    'Infosys Ltd.': 'INFY.NS',
    'State Bank of India': 'SBIN.NS',
    'Larsen & Toubro Ltd.': 'LT.NS',
    'Reliance Industries Ltd.': 'RELIANCE.NS',
    'ITC Ltd.': 'ITC.NS',
    'Titan Co Ltd.': 'TITAN.NS',
    'HCL Technologies Ltd.': 'HCLTECH.NS',
    'Vedanta Ltd.': 'VEDL.NS',
    'Adani Ports & SEZ': 'ADANIPORTS.NS',
    'HDFC Asset Management': 'HDFCAMC.NS',
    'TVS Motor Co Ltd.': 'TVSMOTOR.NS',
    'Hero MotoCorp Ltd.': 'HEROMOTOCO.NS',
    'Max Financial Services': 'MFSL.NS',
    'Bharat Petroleum (BPCL)': 'BPCL.NS',
    'Britannia Industries': 'BRITANNIA.NS',
    'Cummins India Ltd.': 'CUMMINSIND.NS',
    'LIC of India': 'LICI.NS',
    'Tata Steel Ltd.': 'TATASTEEL.NS',
    'InterGlobe Aviation': 'INDIGO.NS',
    'Indian Bank': 'INDIANB.NS',
    'Radico Khaitan Ltd.': 'RADICO.NS',
    'Navin Fluorine Intl': 'NAVINFRL.NS',
    'Mphasis Ltd.': 'MPHASIS.NS',
    'Polycab India Ltd.': 'POLYCAB.NS',
    'Indian Oil Corp (IOCL)': 'IOC.NS',
    'MCX India Ltd.': 'MCX.NS',
    'Lupin Ltd.': 'LUPIN.NS',
    'Shree Cement Ltd.': 'SHREECEM.NS',
    'Hindustan Aeronautics': 'HAL.NS',
    'Apollo Tyres Ltd.': 'APOLLOTYRE.NS',
    'E.I.D. Parry India Ltd.': 'EIDPARRY.NS',
    'Hindustan Petroleum': 'HINDPETRO.NS',
    'Karur Vysya Bank Ltd.': 'KARURVYSYA.NS',
    'JSW Steel Ltd.': 'JSWSTEEL.NS',
    'The Federal Bank Ltd.': 'FEDERALBNK.NS',
    'Marico Ltd.': 'MARICO.NS',
    'Mahindra & Mahindra Ltd.': 'M&M.NS',
    'VA Tech Wabag Ltd.': 'WABAG.NS',
    'Tech Mahindra Ltd.': 'TECHM.NS',
    'PTC India Ltd.': 'PTC.NS',
    'JK Tyre & Industries Ltd.': 'JKTYRE.NS',
    'PVR INOX Ltd.': 'PVRINOX.NS',
    'Hindustan Zinc Ltd.': 'HINDZINC.NS',
    'Laurus Labs Ltd.': 'LAURUSLABS.NS',
    'Sharda Cropchem Ltd.': 'SHARDACROP.NS',
    'Mangalore Refinery (MRPL)': 'MRPL.NS',
    'Jubilant Pharmova Ltd.': 'JUBLPHARMA.NS',
    'Jindal Steel Ltd.': 'JINDALSTEL.NS',
    'Pfizer Ltd.': 'PFIZER.NS',
    'Dr. Lal PathLabs Ltd.': 'LALPATHLAB.NS',
    'Yes Bank Ltd.': 'YESBANK.NS',
    'City Union Bank Ltd.': 'CUB.NS',
    'V-Mart Retail Ltd.': 'VMART.NS',
    'Tata Consultancy Services': 'TCS.NS',
    'Fortis Healthcare Ltd.': 'FORTIS.NS',
    'GMM Pfaudler Ltd.': 'GMMPFAUDLR.NS',
    'Brainbees (FirstCry)': 'FIRSTCRY.NS',
    'Natco Pharma Ltd.': 'NATCOPHARM.NS',
    'CESC Ltd.': 'CESC.NS',
    'Avanti Feeds Ltd.': 'AVANTIFEED.NS',
    'Wipro Ltd.': 'WIPRO.NS',
    'National Aluminium (NALCO)': 'NATIONALUM.NS',
    'Canara Bank': 'CANBK.NS',
    'Ahluwalia Contracts': 'AHLUCONT.NS',
    'Motilal Oswal Financial': 'MOTILALOFS.NS',
    'Kajaria Ceramics Ltd.': 'KAJARIACER.NS',
    'BSE Ltd.': 'BSE.NS',
    'Coforge Ltd.': 'COFORGE.NS',
    'FIEM Industries Ltd.': 'FIEMIND.NS',
    'Aditya Birla Sun Life AMC': 'ABSLAMC.NS',
    'Indraprastha Gas (IGL)': 'IGL.NS',
    'ONGC Ltd.': 'ONGC.NS',
    'Cyient Ltd.': 'CYIENT.NS',
    'KRBL Ltd.': 'KRBL.NS',
    'Lodha Developers (Macrotech)': 'LODHA.NS',
    'Bharat Electronics (BEL)': 'BEL.NS',
    'Shriram Pistons & Rings': 'SHRIRAMPI.NS',
    'Route Mobile Ltd.': 'ROUTE.NS',
    'UPL Ltd.': 'UPL.NS',
    'Rashtriya Chemicals (RCF)': 'RCF.NS',
    'JM Financial Ltd.': 'JMFINANCIL.NS',
    'UTI Asset Management': 'UTIAMC.NS',
    'IndiaMART InterMESH': 'INDIAMART.NS',
    'Chennai Petroleum (CPCL)': 'CHENNPETRO.NS',
    'IRFC Ltd.': 'IRFC.NS',
    'Siemens Energy India': 'SIEMENS.NS',
    'Mahanagar Gas (MGL)': 'MGL.NS',
    'Patel Engineering Ltd.': 'PATELENG.NS',
    'Allcargo Global Ltd.': 'ALLCARGO.NS',
    'eClerx Services Ltd.': 'ECLERX.NS',
    'Raymond Lifestyle Ltd.': 'RAYMOND.NS',
    'Godrej Agrovet Ltd.': 'GODREJAGRO.NS',
    'TVS Supply Chain': 'TVSSCS.NS',
    'RattanIndia Enterprises': 'RTNINDIA.NS',
    'Embassy Developments': 'EMBASSY.NS',
    'Gulf Oil Lubricants': 'GULFOILLUB.NS',
    'Vishal Mega Mart Ltd.': 'VISHALMEGA.NS',
    'UCO Bank': 'UCOBANK.NS',
    'Thyrocare Technologies': 'THYROCARE.NS',
    'Shriram Finance Ltd.': 'SHRIRAMFIN.NS',
    'Nuvoco Vistas Corp': 'NUVOCO.NS',
    'Abbott India Ltd.': 'ABBOTINDIA.NS',
    'Adani Energy Solutions': 'ADANIENSOL.NS',
    'Tejas Networks Ltd.': 'TEJASNET.NS',
    'Schaeffler India Ltd.': 'SCHAEFFLER.NS',
    'CCL Products India': 'CCL.NS',
    'Kalpataru Projects': 'KPIL.NS',
    'JK Cement Ltd.': 'JKCEMENT.NS',
    'Sun Pharma Industries': 'SUNPHARMA.NS',
    'Castrol India Ltd.': 'CASTROLIND.NS',
    'Escorts Kubota Ltd.': 'ESCORTS.NS',
    'Advanced Enzyme Tech': 'ADVENZYMES.NS',
    'Kotak Mahindra Bank': 'KOTAKBANK.NS',
    'Dodla Dairy Ltd.': 'DODLA.NS',
    'New India Assurance': 'NIACL.NS',
    'Allcargo Logistics Ltd.': 'ALLCARGO.NS',
    'Bajaj Holdings': 'BAJAJHLDNG.NS',
    'Go Digit Insurance': 'GODIGIT.NS',
}


pattern = r"([A-Za-z\s\&\.\(\)\-]+?)\s+(\d+\.\d{2})%"
matches = re.findall(pattern, data)

cash_pct = 0.0
filtered = []
for name, pct in matches:
    name = name.strip()
    if not name:
        continue
    weight = float(pct)/100.0
    if 'TREPS' in name or 'Cash' in name:
        cash_pct += weight
        continue
        
    symbol = symbol_map.get(name)
    if not symbol:
        symbol = name.split()[0].upper().replace('.','') + ".NS"
    filtered.append(f'            {{"symbol": "{symbol}", "name": "{name}", "weight": {weight:.4f}}},')


content = f'''    # ── 6. Jio BlackRock Flexi Cap Fund ──────────────────────────────────
    {{
        "id":            "jiob_flexicap",
        "name":          "Jio BlackRock Flexi Cap Fund",
        "amc":           "Jio BlackRock Mutual Fund",
        "category":      "Flexi Cap",
        "risk":          "Very High",
        "amfi_keywords": ["Jio BlackRock Flexi Cap Fund"],
        "mfapi_code":    "160001",
        "expense_ratio":  0.35,
        "cash_pct":      {cash_pct:.4f},
        "portfolio_date": "Feb 2026",
        "holdings": [
'''
content += '\n'.join(filtered)
content += '''
        ],
    },'''

with open('fund_universe.py', 'r', encoding='utf-8') as f:
    lines = f.read()

pattern = re.compile(r'    # ── 6\. Jio BlackRock Flexi Cap Fund ──────────────────────────────────.*?    \},', re.DOTALL)
lines = pattern.sub(content, lines)

with open('fund_universe.py', 'w', encoding='utf-8') as f:
    f.write(lines)

print('Updated fund_universe.py for Jio Blackrock')
