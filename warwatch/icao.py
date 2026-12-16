"""ICAO location indicators -> the country they belong to. Standard library only.

A four-letter ICAO code names an aerodrome or a flight information region (FIR). Its first one or two letters are the
state's nationality letters (ICAO Doc 7910): K the United States, OI Iran, UK Ukraine. A few states share a prefix, or a
territory keeps its own inside another's, so longer prefixes and whole codes are listed where they differ. The longest
match wins.

An oceanic FIR, or one that reaches past a border, is the state's that runs it: New York Oceanic (KZWY) is the United
States'. Country pages say so where they use it (countrysignals.METRICS "airspace_warn").
"""

PREFIX = {
    # single letters: one large state, with its neighbours' two-letter prefixes below
    "C": "CA", "K": "US", "U": "RU", "Y": "AU", "Z": "CN",
    # Pacific (A, N, P)
    "AG": "SB", "AN": "NR", "AY": "PG",
    "NC": "CK", "NF": "FJ", "NFT": "TO", "NG": "KI", "NGF": "TV", "NI": "NU", "NL": "WF", "NS": "WS", "NSTU": "AS",
    "NT": "PF", "NV": "VU", "NW": "NC", "NZ": "NZ",
    "PA": "US", "PF": "US", "PO": "US", "PP": "US", "PH": "US",                       # Alaska, Hawaii
    "PB": "UM", "PJ": "UM", "PM": "UM", "PW": "UM",                                     # US minor outlying islands
    "PC": "KI", "PL": "KI", "PK": "MH", "PT": "FM", "PTRO": "PW",
    "PG": "GU", "PGSN": "MP", "PGRO": "MP", "PGWT": "MP",                               # Guam; Saipan, Rota, Tinian
    # North Atlantic (B)
    "BG": "GL", "BI": "IS", "BK": "XK",
    # West Africa (D, G)
    "DA": "DZ", "DB": "BJ", "DF": "BF", "DG": "GH", "DI": "CI", "DN": "NG", "DR": "NE", "DT": "TN", "DX": "TG",
    "GA": "ML", "GB": "GM", "GC": "ES", "GE": "ES", "GF": "SL", "GG": "GW", "GL": "LR", "GM": "MA", "GO": "SN",
    "GQ": "MR", "GS": "EH", "GU": "GN", "GV": "CV",
    # Northern Europe (E)
    "EB": "BE", "ED": "DE", "ET": "DE", "EE": "EE", "EF": "FI", "EG": "GB", "EGJJ": "JE", "EGJB": "GG", "EGJA": "GG",
    "EGNS": "IM", "EH": "NL", "EI": "IE", "EK": "DK", "EKVG": "FO", "EL": "LU", "EN": "NO", "ENSB": "SJ", "EP": "PL",
    "ES": "SE", "EV": "LV", "EY": "LT",
    # Southern and central Africa (F)
    "FA": "ZA", "FB": "BW", "FC": "CG", "FD": "SZ", "FE": "CF", "FG": "GQ", "FH": "SH", "FI": "MU", "FJ": "IO",
    "FK": "CM", "FL": "ZM", "FM": "MG", "FMC": "KM", "FMCZ": "YT", "FME": "RE", "FN": "AO", "FO": "GA", "FP": "ST",
    "FQ": "MZ", "FS": "SC", "FT": "TD", "FV": "ZW", "FW": "MW", "FX": "LS", "FY": "NA", "FZ": "CD",
    # Eastern Africa (H)
    "HA": "ET", "HB": "BI", "HC": "SO", "HD": "DJ", "HE": "EG", "HH": "ER", "HJ": "SS", "HK": "KE", "HL": "LY",
    "HR": "RW", "HS": "SD", "HT": "TZ", "HU": "UG",
    # Southern Europe, Israel, Palestine, Turkey (L)
    "LA": "AL", "LB": "BG", "LC": "CY", "LD": "HR", "LE": "ES", "LF": "FR", "LFVP": "PM", "LG": "GR", "LH": "HU",
    "LI": "IT", "LJ": "SI", "LK": "CZ", "LL": "IL", "LM": "MT", "LN": "MC", "LO": "AT", "LP": "PT", "LQ": "BA",
    "LR": "RO", "LS": "CH", "LT": "TR", "LU": "MD", "LV": "PS", "LW": "MK", "LX": "GI", "LY": "RS", "LYPG": "ME",
    "LYTV": "ME", "LYBR": "ME", "LYNK": "ME", "LZ": "SK",
    # Central America and Mexico (M)
    "MB": "TC", "MD": "DO", "MG": "GT", "MH": "HN", "MK": "JM", "MM": "MX", "MN": "NI", "MP": "PA", "MR": "CR",
    "MS": "SV", "MT": "HT", "MU": "CU", "MW": "KY", "MY": "BS", "MZ": "BZ",
    # Middle East and Pakistan (O)
    "OA": "AF", "OB": "BH", "OE": "SA", "OI": "IR", "OJ": "JO", "OK": "KW", "OL": "LB", "OM": "AE", "OO": "OM",
    "OP": "PK", "OR": "IQ", "OS": "SY", "OT": "QA", "OY": "YE",
    # East Asia (R)
    "RC": "TW", "RJ": "JP", "RK": "KR", "RO": "JP", "RP": "PH",
    # South America (S)
    "SA": "AR", "SB": "BR", "SD": "BR", "SI": "BR", "SJ": "BR", "SN": "BR", "SS": "BR", "SW": "BR", "SC": "CL",
    "SE": "EC", "SF": "FK", "SG": "PY", "SK": "CO", "SL": "BO", "SM": "SR", "SO": "GF", "SP": "PE", "SU": "UY",
    "SV": "VE", "SY": "GY",
    # Caribbean (T)
    "TA": "AG", "TB": "BB", "TD": "DM", "TF": "GP", "TFFF": "MQ", "TFFJ": "BL", "TFFG": "MF", "TG": "GD", "TI": "VI",
    "TJ": "PR", "TK": "KN", "TL": "LC", "TN": "CW", "TNCA": "AW", "TNCM": "SX", "TNCB": "BQ", "TNCE": "BQ",
    "TNCS": "BQ", "TQ": "AI", "TR": "MS", "TT": "TT", "TU": "VG", "TV": "VC", "TX": "BM",
    # Former Soviet states (U, inside Russia's U)
    "UA": "KZ", "UAF": "KG", "UB": "AZ", "UC": "KG", "UD": "AM", "UG": "GE", "UK": "UA", "UM": "BY", "UMK": "RU",
    "UT": "UZ", "UTA": "TM", "UTD": "TJ",
    # South and Southeast Asia (V, W)
    "VA": "IN", "VE": "IN", "VI": "IN", "VO": "IN", "VC": "LK", "VD": "KH", "VG": "BD", "VH": "HK", "VL": "LA",
    "VM": "MO", "VN": "NP", "VQ": "BT", "VR": "MV", "VT": "TH", "VV": "VN", "VY": "MM",
    "WA": "ID", "WI": "ID", "WQ": "ID", "WR": "ID", "WB": "MY", "WBSB": "BN", "WBAK": "BN", "WM": "MY", "WP": "TL",
    "WS": "SG",
    # Australia's external territories (Y)
    "YSNF": "NF", "YPXM": "CX", "YPCC": "CC",
    # China's neighbours (Z)
    "ZK": "KP", "ZM": "MN",
}


def country(code):
    """A four-letter ICAO location (aerodrome or FIR) -> ISO 3166 alpha-2, or None (a US three-letter location, a blank)."""
    code = str(code or "").strip().upper()
    if len(code) != 4 or not code.isalpha():
        return None
    for n in (4, 3, 2, 1):
        iso = PREFIX.get(code[:n])
        if iso:
            return iso
    return None
