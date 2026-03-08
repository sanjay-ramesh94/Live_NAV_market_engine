import re
import json

data = """Reliance Industries Ltd.9.46%JIO Financial Services Ltd.5.62%TREPS / Cash & Equivalents4.95%RBL Bank Ltd.4.14%Aegis Logistics Ltd.3.52%ICICI Bank Ltd.3.03%Adani Power Ltd.2.99%Sun TV Network Ltd.2.98%Piramal Finance Ltd.2.76%Anand Rathi Wealth Ltd.2.50%Poly Medicure Ltd.2.42%Ventive Hospitality Ltd.2.22%Aster DM Healthcare Ltd.2.10%HFCL Ltd.1.95%Bikaji Foods International Ltd.1.88%Adani Enterprises Ltd.1.85%Capri Global Capital Ltd.1.76%NBCC (India) Ltd.1.74%Adani Green Energy Ltd.1.72%Bayer CropScience Ltd.1.71%Arvind Ltd.1.70%Viyash Scientific Limited1.68%Usha Martin Ltd.1.60%Aditya Birla Lifestyle Brands Ltd.1.53%Pfizer Ltd.1.45%Zydus Wellness Ltd.1.40%Minda Corporation Ltd.1.32%Marathon Nextgen Realty Ltd.1.25%Welspun Enterprises Ltd.1.16%Welspun Corp Ltd.1.15%Strides Pharma Science Ltd.1.14%Keystone Realtors Ltd.1.13%Samvardhana Motherson International Ltd.1.09%Jubilant Pharmova Ltd.1.06%The Karnataka Bank Ltd.0.98%Gland Pharma Ltd.0.95%NCC Ltd.0.94%E.I.D. - Parry (India) Ltd.0.92%Just Dial Ltd.0.92%Orchid Pharma Ltd.0.88%Anthem Biosciences Ltd.0.81%Afcons Infrastructure Ltd.0.80%JM Financial Ltd.0.79%HDFC Life Insurance Co Ltd.0.62%Alivus Life Sciences Ltd.0.61%Aarti Industries Ltd.0.57%TVS Srichakra Ltd.0.56%IRB Infrastructure Developers Ltd.0.56%EPL Ltd.0.55%Welspun Living Ltd.0.55%91 Day Treasury Bill (17/04/2026)0.53%Gujarat State Fertilizers & Chemicals Ltd.0.52%Juniper Hotels Ltd.0.50%HDFC Bank Ltd.0.48%Apeejay Surrendra Park Hotels Ltd.0.47%Aditya Birla Fashion and Retail Ltd.0.44%K.P.R. Mill Ltd.0.42%Aptus Value Housing Finance India Ltd.0.37%Black Box Ltd.0.35%Indoco Remedies Ltd.0.33%Nitin Spinners Ltd.0.33%BASF India Ltd.0.31%Balrampur Chini Mills Ltd.0.29%Sula Vineyards Ltd.0.28%Bata India Ltd.0.28%Rishabh Instruments Ltd.0.26%Maharashtra Seamless Ltd.0.25%Man Infraconstruction Ltd.0.24%Suven Life Sciences Ltd.0.23%SMS Pharmaceuticals Ltd.0.22%91 Day Treasury Bill (26/02/2026)0.22%Oswal Pumps Ltd.0.21%Castrol India Ltd.0.21%Vinati Organics Ltd.0.20%S.P. Apparels Ltd.0.20%Embassy Developments Ltd.0.19%Himadri Speciality Chemical Ltd.0.19%Orissa Minerals Development Company Ltd.0.18%Intellect Design Arena Ltd.0.17%Prime Securities Ltd.0.17%91 Day Treasury Bill (30/04/2026)0.17%Capacit'e Infraprojects Ltd.0.16%Exicom Tele-Systems Ltd.0.16%Digitide Solutions Ltd.0.11%Mahindra Holidays & Resorts India Ltd.0.11%Indian Hume Pipe Company Ltd.0.11%Newgen Software Technologies Ltd.0.11%Graphite India Ltd.0.10%Sanofi India Ltd.0.09%Ethos Ltd.0.09%Sai Silks (Kalamandir) Ltd.0.09%Vishnu Prakash R Punglia Ltd.0.08%Oriental Hotels Ltd.0.08%91 Day Treasury Bill (23/04/2026)0.07%Best Agrolife Ltd.0.05%Gillette India Ltd.0.05%Stanley Lifestyles Ltd.0.05%Ravindra Energy Ltd.0.04%Primo Chemicals Ltd.0.03%Om Infra Ltd.0.00%Quant Gilt Fund Direct - Growth0.00%"""
data = data.replace('\r', '').replace('\n', '')

pattern = r"([^0-9%]+?)(\d+\.\d{2})%"
matches = re.findall(pattern, data)

symbol_map = {
    'Reliance Industries Ltd.': 'RELIANCE.NS',
    'JIO Financial Services Ltd.': 'JIOFIN.NS',
    'RBL Bank Ltd.': 'RBLBANK.NS',
    'Aegis Logistics Ltd.': 'AEGISCHEM.NS',
    'ICICI Bank Ltd.': 'ICICIBANK.NS',
    'Adani Power Ltd.': 'ADANIPOWER.NS',
    'Sun TV Network Ltd.': 'SUNTV.NS',
    'Piramal Finance Ltd.': 'PEL.NS',
    'Anand Rathi Wealth Ltd.': 'ANANDRATHI.NS',
    'Poly Medicure Ltd.': 'POLYMED.NS',
    'Aster DM Healthcare Ltd.': 'ASTERDM.NS',
    'HFCL Ltd.': 'HFCL.NS',
    'Bikaji Foods International Ltd.': 'BIKAJI.NS',
    'Adani Enterprises Ltd.': 'ADANIENT.NS',
    'Capri Global Capital Ltd.': 'CGCL.NS',
    'NBCC (India) Ltd.': 'NBCC.NS',
    'Adani Green Energy Ltd.': 'ADANIGREEN.NS',
    'Bayer CropScience Ltd.': 'BAYERCROP.NS',
    'Arvind Ltd.': 'ARVIND.NS',
    'Usha Martin Ltd.': 'USHAMART.NS',
    'Pfizer Ltd.': 'PFIZER.NS',
    'Zydus Wellness Ltd.': 'ZYDUSWELL.NS',
    'Minda Corporation Ltd.': 'MINDACORP.NS',
    'Marathon Nextgen Realty Ltd.': 'MARATHON.NS',
    'Welspun Enterprises Ltd.': 'WELENT.NS',
    'Welspun Corp Ltd.': 'WELCORP.NS',
    'Strides Pharma Science Ltd.': 'STAR.NS',
    'Keystone Realtors Ltd.': 'RUSTOMJEE.NS',
    'Samvardhana Motherson International Ltd.': 'MOTHERSON.NS',
    'Jubilant Pharmova Ltd.': 'JUBLPHARMA.NS',
    'The Karnataka Bank Ltd.': 'KTKBANK.NS',
    'Gland Pharma Ltd.': 'GLAND.NS',
    'NCC Ltd.': 'NCC.NS',
    'E.I.D. - Parry (India) Ltd.': 'EIDPARRY.NS',
    'Just Dial Ltd.': 'JUSTDIAL.NS',
    'Orchid Pharma Ltd.': 'ORCHPHARMA.NS',
    'Afcons Infrastructure Ltd.': 'AFCONS.NS',
    'JM Financial Ltd.': 'JMFINANCIL.NS',
    'HDFC Life Insurance Co Ltd.': 'HDFCLIFE.NS',
    'Aarti Industries Ltd.': 'AARTIIND.NS',
    'TVS Srichakra Ltd.': 'TVSSRICHAK.NS',
    'IRB Infrastructure Developers Ltd.': 'IRB.NS',
    'EPL Ltd.': 'EPL.NS',
    'Welspun Living Ltd.': 'WELSPUNLIV.NS',
    'Gujarat State Fertilizers & Chemicals Ltd.': 'GSFC.NS',
    'Juniper Hotels Ltd.': 'JUNIPER.NS',
    'HDFC Bank Ltd.': 'HDFCBANK.NS',
    'Apeejay Surrendra Park Hotels Ltd.': 'PARK.NS',
    'Aditya Birla Fashion and Retail Ltd.': 'ABFRL.NS',
    'Aditya Birla Lifestyle Brands Ltd.': 'ABLB.NS',
    'K.P.R. Mill Ltd.': 'KPRMILL.NS',
    'Aptus Value Housing Finance India Ltd.': 'APTUS.NS',
    'Black Box Ltd.': 'BBOX.NS',
    'Indoco Remedies Ltd.': 'INDOCO.NS',
    'Nitin Spinners Ltd.': 'NITINSPIN.NS',
    'BASF India Ltd.': 'BASF.NS',
    'Balrampur Chini Mills Ltd.': 'BALRAMCHIN.NS',
    'Sula Vineyards Ltd.': 'SULA.NS',
    'Bata India Ltd.': 'BATAINDIA.NS',
    'Rishabh Instruments Ltd.': 'RISHABH.NS',
    'Maharashtra Seamless Ltd.': 'MAHSEAMLES.NS',
    'Man Infraconstruction Ltd.': 'MANINFRA.NS',
    'Suven Life Sciences Ltd.': 'SUVEN.NS',
    'SMS Pharmaceuticals Ltd.': 'SMSPHARMA.NS',
    'Castrol India Ltd.': 'CASTROLIND.NS',
    'Vinati Organics Ltd.': 'VINATIORGA.NS',
    'S.P. Apparels Ltd.': 'SPAL.NS',
    'Embassy Developments Ltd.': 'EMBASSY.NS',
    'Himadri Speciality Chemical Ltd.': 'HSCL.NS',
    'Orissa Minerals Development Company Ltd.': 'ORISSAMINE.NS',
    'Intellect Design Arena Ltd.': 'INTELLECT.NS',
    'Prime Securities Ltd.': 'PRIMESECU.NS',
    'Capacit\'e Infraprojects Ltd.': 'CAPACITE.NS',
    'Exicom Tele-Systems Ltd.': 'EXICOM.NS',
    'Mahindra Holidays & Resorts India Ltd.': 'MHRIL.NS',
    'Indian Hume Pipe Company Ltd.': 'INDIANHUME.NS',
    'Newgen Software Technologies Ltd.': 'NEWGEN.NS',
    'Graphite India Ltd.': 'GRAPHITE.NS',
    'Sanofi India Ltd.': 'SANOFI.NS',
    'Ethos Ltd.': 'ETHOSLTD.NS',
    'Sai Silks (Kalamandir) Ltd.': 'KALAMANDIR.NS',
    'Vishnu Prakash R Punglia Ltd.': 'VPRPL.NS',
    'Oriental Hotels Ltd.': 'ORIENTHOT.NS',
    'Best Agrolife Ltd.': 'BESTAGRO.NS',
    'Gillette India Ltd.': 'GILLETTE.NS',
    'Stanley Lifestyles Ltd.': 'STANLEY.NS',
    'Ravindra Energy Ltd.': 'RAVINDRA.NS',
    'Primo Chemicals Ltd.': 'PRIMO.NS',
    'Om Infra Ltd.': 'OMINFRA.NS',
}

cash_total = 0.0
holdings = []
for name, pct in matches:
    name = name.strip()
    weight = float(pct) / 100.0
    
    if "Treasury Bill" in name or "TREPS" in name or "Gilt Fund" in name:
        cash_total += weight
        continue
        
    symbol = symbol_map.get(name, name.split()[0].upper() + ".NS") # fallback
    holdings.append({'symbol': symbol, 'name': name, 'weight': weight})

with open('out.json', 'w', encoding='utf-8') as f:
    json.dump({"cash_pct": cash_total, "holdings": holdings}, f, indent=4)
