import yfinance as yf

symbols = [
    'MCX.NS', 'BEL.NS', 'MUTHOOTFIN.NS', 'PTCIL.NS', 'PAYTM.NS', 
    'WAAREEENER.NS', 'TVSMOTOR.NS', 'APARINDS.NS', 'SHRIRAMFIN.NS', 
    'POLICYBZR.NS', 'PRESTIGE.NS', 'BDL.NS', 'CGPOWER.NS', 'BAJFINANCE.NS', 
    'MOTHERSON.NS', 'AMBER.NS', 'FLUOROCHEM.NS', 'HAL.NS', 'PREMIERENE.NS', 
    'ZENTEC.NS', 'SUZLON.NS', 'CHOLAFIN.NS', 'OLAELEC.NS', 'V2RETAIL.NS', 
    'ANGELONE.NS', 'GET&D.NS', 'RELIGARE.NS', 'INDUSINDBK.NS', 
    'IDFCFIRSTB.NS', 'ABCAPITAL.NS',
    
    # some tricky ones:
    'ETERNAL.NS', 'BILLION.NS', 'ONESOURCE.NS', 'ATHER.NS', 'GE.NS'
]

for s in symbols:
    info = yf.Ticker(s).info
    print(f"{s}: {info.get('shortName', info.get('longName', 'NOT FOUND'))}")
