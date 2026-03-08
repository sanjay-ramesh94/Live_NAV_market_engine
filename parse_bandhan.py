import re
import json

data = """Bandhan Small Cap Fund - Full Portfolio WeightageNo.Company NameWeightage (%)No.Company NameWeightage (%)1Sobha Ltd.3.64%31Inox Wind Ltd.0.76%2REC Ltd.3.52%32Senco Gold Ltd.0.75%3LT Foods Ltd.2.39%33Strides Pharma Science Ltd.0.69%4The South Indian Bank Ltd.2.07%34Godawari Power And Ispat Ltd.0.69%5Info Edge (India) Ltd.1.44%35Kirloskar Oil Engines Ltd.0.69%6Arvind Ltd.1.43%36Bharat Coking Coal Ltd.0.69%7PNB Housing Finance Ltd.1.37%37Sanathan Textiles Ltd.0.68%8Cholamandalam Financial1.31%38SIS Ltd.0.64%9GE Shipping Company Ltd.1.30%39LIC Housing Finance Ltd.0.63%10Yatharth Hospital1.18%40Mastek Ltd.0.63%11State Bank of India1.17%41Prestige Estates Projects Ltd.0.62%12DCB Bank Ltd.1.15%42Nitin Spinners Ltd.0.61%13The Karnataka Bank Ltd.1.13%43P N Gadgil Jewellers Ltd.0.60%14Cyient Ltd.1.12%44IndusInd Bank Ltd.0.59%15Godrej Industries Ltd.1.08%45Axis Bank Ltd.0.57%16Apar Industries Ltd.1.07%46Sky Gold And Diamonds Ltd.0.57%17TARC Ltd.1.07%47Manappuram Finance Ltd.0.56%18TVS Holdings Ltd.1.06%48Fedbank Financial Services0.54%19Jubilant Pharmova Ltd.1.06%49Arvind Smartspaces Ltd.0.54%20Glenmark Pharmaceuticals Ltd.1.00%50Pace Digitek Ltd.0.54%21One97 Communications (Paytm)0.94%51ICICI Lombard General Ins.0.52%22Repco Home Finance Ltd.0.92%52Aditya Birla Real Estate Ltd.0.51%23GIC of India0.90%53Vintage Coffee & Beverages0.51%24Power Finance Corporation0.89%54Paradeep Phosphates Ltd.0.50%25Rashi Peripherals Ltd.0.89%55Deepak Fertilisers0.49%26PCBL Chemical Ltd.0.85%56Tata Communications Ltd.0.48%27Shaily Engineering Plastics0.84%57Can Fin Homes Ltd.0.47%28Saatvik Green Energy Ltd.0.82%58Jubilant Ingrevia Ltd.0.47%29Angel One Ltd.0.80%59Epigral Ltd.0.47%30Piramal Pharma Ltd.0.78%60Signatureglobal (India) Ltd.0.46%Weights: 0.45% to 0.30%Amara Raja Energy (0.45%) | 62. SH Kelkar (0.45%) | 63. Grasim Ind. (0.44%) | 64. eClerx Services (0.44%) | 65. Wockhardt Ltd. (0.43%) | 66. Hi-Tech Pipes (0.43%) | 67. Cohance Lifesciences (0.43%) | 68. Aptus Value Housing (0.42%) | 69. Vedanta Ltd. (0.41%) | 70. Kolte-Patil Developers (0.41%) | 71. Aurobindo Pharma (0.40%) | 72. NCC Ltd. (0.40%) | 73. Jupiter Wagons (0.40%) | 74. Akums Drugs (0.40%) | 75. Birlasoft Ltd. (0.39%) | 76. Nuvama Wealth (0.39%) | 77. Hindustan Zinc (0.38%) | 78. Neuland Labs (0.38%) | 79. Ethos Ltd. (0.38%) | 80. Shilpa Medicare (0.37%) | 81. Baazar Style Retail (0.37%) | 82. Styrenix Performance (0.36%) | 83. Mahindra Lifespace (0.36%) | 84. Kewal Kiran Clothing (0.36%) | 85. Ujjivan Small Finance Bank (0.36%) | 86. E2E Networks (0.35%) | 87. Juniper Hotels (0.35%) | 88. Tilaknagar Industries (0.34%) | 89. Syrma SGS Tech (0.34%) | 90. Sunteck Realty (0.33%) | 91. Aditya Birla Fashion (0.33%) | 92. EPACK Durable (0.33%) | 93. Kirloskar Ferrous (0.32%) | 94. KEC International (0.32%) | 95. Birla Corp. (0.31%) | 96. Eternal Ltd. (0.31%) | 97. JSW Cement (0.31%) | 98. Pennar Industries (0.30%) | 99. EFC Ltd. (0.30%) | 100. Eris Lifesciences (0.30%).Weights: 0.29% to 0.20%Sansera Eng. (0.30%) | 102. HPCL (0.29%) | 103. Crompton Greaves (0.29%) | 104. KFin Tech (0.29%) | 105. Vikram Solar (0.29%) | 106. Bank of Baroda (0.28%) | 107. Kilburn Eng. (0.28%) | 108. Marksans Pharma (0.28%) | 109. Stove Kraft (0.28%) | 110. Star Health (0.27%) | 111. Max Estates (0.27%) | 112. Vishnu Chemicals (0.26%) | 113. Usha Martin (0.26%) | 114. CAMS (0.26%) | 115. Samvardhana Motherson (0.25%) | 116. Inox Green Energy (0.25%) | 117. Sagility Ltd. (0.25%) | 118. Onesource Specialty Pharma (0.25%) | 119. NLC India (0.24%) | 120. Electronics Mart (0.24%) | 121. RHI Magnesita (0.23%) | 122. Krsnaa Diagnostics (0.23%) | 123. AWL Agri Business (0.23%) | 124. Updater Services (0.23%) | 125. Apeejay Surrendra Hotels (0.23%) | 126. JB Chemicals (0.22%) | 127. Pondy Oxides (0.22%) | 128. Motilal Oswal Financial (0.22%) | 129. GPT Healthcare (0.22%) | 130. CESC Ltd. (0.21%) | 131. Archean Chemical (0.21%) | 132. Emcure Pharma (0.21%) | 133. Aarti Industries (0.20%) | 134. Blue Star Ltd. (0.20%) | 135. Steel Strips Wheels (0.20%) | 136. Triveni Eng. (0.20%) | 137. Lumax Auto (0.20%) | 138. Aster DM Healthcare (0.20%) | 139. Vidya Wires (0.20%) | 140. Power Mech Projects (0.19%).Weights: 0.19% to 0.10%ACME Solar (0.19%) | 142. Bombay Burmah (0.18%) | 143. Spicejet Ltd. (0.18%) | 144. Medplus Health (0.18%) | 145. Awfis Space (0.18%) | 146. Ecos Mobility (0.18%) | 147. GMM Pfaudler (0.17%) | 148. Flair Writing (0.17%) | 149. Kirloskar Pneumatic (0.16%) | 150. Indus Towers (0.16%) | 151. Skipper Ltd. (0.16%) | 152. Keystone Realtors (0.16%) | 153. Sai Life Sciences (0.16%) | 154. Quess Corp (0.15%) | 155. Metropolis Healthcare (0.15%) | 156. Greenpanel Ind. (0.15%) | 157. Clean Science (0.15%) | 158. Aditya Birla Sun Life AMC (0.15%) | 159. Eureka Forbes (0.15%) | 160. TruAlt Bioenergy (0.15%) | 161. Emami Ltd. (0.14%) | 162. JK Lakshmi Cement (0.14%) | 163. Ramco Cements (0.14%) | 164. Narayana Hrudayalaya (0.14%) | 165. KIMS (0.14%) | 166. NTPC Green Energy (0.14%) | 167. Greenply Ind. (0.13%) | 168. Heritage Foods (0.13%) | 169. Kotak Mahindra Bank (0.13%) | 170. Sterlite Tech (0.13%) | 171. Redington Ltd. (0.13%) | 172. Edelweiss Financial (0.13%) | 173. Jyothy Labs (0.13%) | 174. Satin Creditcare (0.13%) | 175. Sapphire Foods (0.13%) | 176. RR Kabel (0.13%) | 177. Time Technoplast (0.12%) | 178. Landmark Cars (0.12%) | 179. Oswal Pumps (0.12%) | 180. Orchid Pharma (0.11%) | 181. Alicon Castalloy (0.11%) | 182. Jindal Saw (0.11%) | 183. Zee Entertainment (0.11%) | 184. Gulf Oil (0.11%) | 185. Indiamart (0.11%) | 186. Wakefit Innovations (0.11%) | 187. Exide Industries (0.10%) | 188. JK Tyre (0.10%) | 189. Rane Holdings (0.10%) | 190. Brigade Hotel Ventures (0.10%).Weights: 0.09% to 0.00%FDC Ltd. (0.09%) | 192. Filatex India (0.09%) | 193. Garware Hi-Tech (0.09%) | 194. VRL Logistics (0.09%) | 195. Amanta Healthcare (0.09%) | 196. Suryoday SFB (0.09%) | 197. Innova Captab (0.09%) | 198. Concord Enviro (0.09%) | 199. Aegis Vopak (0.09%) | 200. Artemis Medicare (0.08%) | 201. Windlas Biotech (0.08%) | 202. Bansal Wire (0.08%) | 203. Ventive Hospitality (0.08%) | 204. Saregama India (0.07%) | 205. Mayur Uniquoters (0.07%) | 206. JK Paper (0.07%) | 207. V2 Retail (0.07%) | 208. Amber Enterprises (0.07%) | 209. Vedant Fashions (0.07%) | 210. TBO Tek (0.07%) | 211. All Time Plastics (0.07%) | 212. Finolex Cables (0.06%) | 213. Kajaria Ceramics (0.06%) | 214. National Aluminium (0.06%) | 215. Thirumalai Chemicals (0.06%) | 216. Arvind Fashions (0.06%) | 217. BlackBuck (0.06%) | 218. Jain Resource Recycling (0.06%) | 219. Sudeep Pharma (0.06%) | 220. Astrazeneca Pharma (0.05%) | 221. Ellenbarrie Gases (0.05%) | 222. MOIL Ltd. (0.05%) | 223. IRM Energy (0.05%) | 224. Jyoti CNC Automation (0.05%) | 225. Godavari Biorefineries (0.05%) | 226. Digitide Solutions (0.05%) | 227. Chemplast Sanmar (0.04%) | 228. PVR Inox (0.04%) | 229. Gujarat State Petronet (0.04%) | 230. Poly Medicure (0.03%) | 231. CSB Bank (0.03%) | 232. Yatra Online (0.03%) | 233. Bluspring Enterprises (0.03%) | 234. Finbud Financial (0.03%) | 235. Pine Labs (0.03%) | 236. Nephrocare Health (0.03%) | 237. Butterfly Gandhimathi (0.02%) | 238. Sudarshan Chemical (0.02%) | 239. GNA Axles (0.02%) | 240. Orient Electric (0.02%) | 241. Rishabh Instruments (0.02%) | 242. Bajel Projects (0.02%) | 243. DAM Capital (0.02%) | 244. STL Networks (0.02%) | 245. GK Energy (0.01%) | 246. PTC India Financial (0.00%)"""

matches = []
# Part 1: Top 60
part1 = re.findall(r"(?:^|\%|Weights:.*?)([A-Za-z\s\&\.\(\)\-]+?)(\d+\.\d{2})\%", data)
for m in part1:
    name = re.sub(r'^\d+\.?\s*', '', m[0]).strip()
    if name and len(name) > 2 and "Weights" not in name and "Portfolio" not in name:
        matches.append((name, m[1]))

# Part 2: Rest
part2 = re.findall(r"([A-Za-z\s\&\.\-]+?)\s*\(\s*(\d+\.\d{2})\s*\%\)", data)
for m in part2:
    name = re.sub(r'^\d+\.?\s*', '', m[0]).strip()
    if name and len(name) > 2 and "Weights" not in name:
        matches.append((name, m[1]))

symbol_map = {
    'Sobha Ltd.': 'SOBHA.NS',
    'REC Ltd.': 'RECLTD.NS',
    'LT Foods Ltd.': 'DAAWAT.NS',
    'The South Indian Bank Ltd.': 'SOUTHBANK.NS',
    'Info Edge (India) Ltd.': 'NAUKRI.NS',
    'Arvind Ltd.': 'ARVIND.NS',
    'PNB Housing Finance Ltd.': 'PNBHOUSING.NS',
    'Cholamandalam Financial': 'CHOLAHLDNG.NS',
    'GE Shipping Company Ltd.': 'GESHIP.NS',
    'Yatharth Hospital': 'YATHARTH.NS',
    'State Bank of India': 'SBIN.NS',
    'DCB Bank Ltd.': 'DCBBANK.NS',
    'The Karnataka Bank Ltd.': 'KTKBANK.NS',
    'Cyient Ltd.': 'CYIENT.NS',
    'Godrej Industries Ltd.': 'GODREJIND.NS',
    'Apar Industries Ltd.': 'APARINDS.NS',
    'TARC Ltd.': 'TARC.NS',
    'TVS Holdings Ltd.': 'TVSHLTD.NS',
    'Jubilant Pharmova Ltd.': 'JUBLPHARMA.NS',
    'Glenmark Pharmaceuticals Ltd.': 'GLENMARK.NS',
    'One97 Communications (Paytm)': 'PAYTM.NS',
    'Repco Home Finance Ltd.': 'REPCOHOME.NS',
    'GIC of India': 'GICRE.NS',
    'Power Finance Corporation': 'PFC.NS',
    'Rashi Peripherals Ltd.': 'RPTECH.NS',
    'PCBL Chemical Ltd.': 'PCBL.NS',
    'Shaily Engineering Plastics': 'SHAILY.NS',
    'Saatvik Green Energy Ltd.': 'SAATVIK.NS',
    'Angel One Ltd.': 'ANGELONE.NS',
    'Piramal Pharma Ltd.': 'PPLPHARMA.NS',
    'Inox Wind Ltd.': 'INOXWIND.NS',
    'Senco Gold Ltd.': 'SENCO.NS',
    'Strides Pharma Science Ltd.': 'STAR.NS',
    'Godawari Power And Ispat Ltd.': 'GPIL.NS',
    'Kirloskar Oil Engines Ltd.': 'KIRLOSENG.NS',
    'Bharat Coking Coal Ltd.': 'BCCL.NS',
    'Sanathan Textiles Ltd.': 'SANATHAN.NS',
    'SIS Ltd.': 'SIS.NS',
    'LIC Housing Finance Ltd.': 'LICHSGFIN.NS',
    'Mastek Ltd.': 'MASTEK.NS',
    'Prestige Estates Projects Ltd.': 'PRESTIGE.NS',
    'Nitin Spinners Ltd.': 'NITINSPIN.NS',
    'P N Gadgil Jewellers Ltd.': 'PNGJL.NS',
    'IndusInd Bank Ltd.': 'INDUSINDBK.NS',
    'Axis Bank Ltd.': 'AXISBANK.NS',
    'Sky Gold And Diamonds Ltd.': 'SKYGOLD.NS',
    'Manappuram Finance Ltd.': 'MANAPPURAM.NS',
    'Fedbank Financial Services': 'FEDFINA.NS',
    'Arvind Smartspaces Ltd.': 'ARVSMART.NS',
    'Pace Digitek Ltd.': 'PACE.NS',
    'ICICI Lombard General Ins.': 'ICICIGI.NS',
    'Aditya Birla Real Estate Ltd.': 'ABREL.NS',
    'Vintage Coffee & Beverages': 'VINTAGE.BO',
    'Paradeep Phosphates Ltd.': 'PARADEEP.NS',
    'Deepak Fertilisers': 'DEEPAKFERT.NS',
    'Tata Communications Ltd.': 'TATACOMM.NS',
    'Can Fin Homes Ltd.': 'CANFINHOME.NS',
    'Jubilant Ingrevia Ltd.': 'JUBLINGREA.NS',
    'Epigral Ltd.': 'EPIGRAL.NS',
    'Signatureglobal (India) Ltd.': 'SIGNATURE.NS',
}

filtered = []
for name, pct in matches:
    name = name.strip()
    if not name or "Weight" in name:
        continue
    weight = float(pct)/100.0
    symbol = symbol_map.get(name)
    if not symbol:
        symbol = name.split()[0].upper().replace('.','') + ".NS"
    filtered.append(f'            {{"symbol": "{symbol}", "name": "{name}", "weight": {weight:.4f}}},')

content = f'''    # ── 7. Bandhan Small Cap Fund ────────────────────────────────────────
    {{
        "id":            "bandhan_smallcap",
        "name":          "Bandhan Small Cap Fund",
        "amc":           "Bandhan Mutual Fund",
        "category":      "Small Cap",
        "risk":          "Very High",
        "amfi_keywords": ["Bandhan Small Cap Fund"],
        "mfapi_code":    "147820", 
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

pattern = re.compile(r'    # ── 7\. Bandhan Small Cap Fund ────────────────────────────────────────.*?    \},', re.DOTALL)
lines = pattern.sub(content, lines)

with open('fund_universe.py', 'w', encoding='utf-8') as f:
    f.write(lines)

print(f'Updated fund_universe.py for Bandhan (Found {len(filtered)} matches)')
