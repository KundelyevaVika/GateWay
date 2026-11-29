"""Turns raw OpenSky movements into the flight board used by the app.

Real: call signs, airlines, other airport, times (shifted to today by default).
Simulated (listed in every flight's `simulated_fields`): gates, baggage belts, delays,
cancellations and boarding times. The live status (boarding, departed...) is not stored:
FlightService derives it from the current time on every request.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

from gateway.ingest.airports import BRATISLAVA, AirportProfile
from gateway.ingest.bts_board import BoardRow, map_status
from gateway.services.flights import BOARDING_CLOSES_MIN, BOARDING_OPENS_MIN
from gateway.services.places import PlaceService

HOME_ICAO = BRATISLAVA.icao      # kept for backwards compatibility; use converter.profile
HOME_CITY = BRATISLAVA.city

# ICAO -> (IATA, City, Country, Lat, Lon)
AIRPORT_DETAILS: dict[str, tuple[str, str, str, float, float]] = {
    "LZIB": ("BTS", "Bratislava", "Slovakia", 48.1702, 17.2127),
    "LZKZ": ("KSC", "Košice", "Slovakia", 48.6631, 21.2411),
    "LZTT": ("TAT", "Poprad-Tatry", "Slovakia", 49.0736, 20.2411),
    "BKPR": ("PRN", "Pristina", "Kosovo", 42.5728, 21.0358),
    "EBBR": ("BRU", "Brussels", "Belgium", 50.9014, 4.4844),
    "EBCI": ("CRL", "Brussels Charleroi", "Belgium", 50.4592, 4.4538),
    "EDDM": ("MUC", "Munich", "Germany", 48.3538, 11.7861),
    "EDDP": ("LEJ", "Leipzig", "Germany", 51.4239, 12.2364),
    "EDTY": ("SHA", "Schwäbisch Hall", "Germany", 49.1183, 9.7839),
    "EGCC": ("MAN", "Manchester", "United Kingdom", 53.3537, -2.2750),
    "EGGW": ("LTN", "London Luton", "United Kingdom", 51.8747, -0.3683),
    "EGSS": ("STN", "London Stansted", "United Kingdom", 51.8850, 0.2350),
    "EHBK": ("MST", "Maastricht", "Netherlands", 50.9117, 5.7701),
    "EIDW": ("DUB", "Dublin", "Ireland", 53.4213, -6.2701),
    "ENGM": ("OSL", "Oslo", "Norway", 60.1976, 11.1004),
    "EPMO": ("WMI", "Warsaw Modlin", "Poland", 52.4511, 20.6518),
    "LBSF": ("SOF", "Sofia", "Bulgaria", 42.6952, 23.4062),
    "LCPH": ("PFO", "Paphos", "Cyprus", 34.7180, 32.4857),
    "LDPL": ("PUY", "Pula", "Croatia", 44.8935, 13.9222),
    "LDZA": ("ZAG", "Zagreb", "Croatia", 45.7429, 16.0688),
    "LEAL": ("ALC", "Alicante", "Spain", 38.2822, -0.5582),
    "LEBL": ("BCN", "Barcelona", "Spain", 41.2974, 2.0833),
    "LEMG": ("AGP", "Málaga", "Spain", 36.6749, -4.4991),
    "LETO": ("TOJ", "Madrid Torrejón", "Spain", 40.4967, -3.4458),
    "LFMN": ("NCE", "Nice", "France", 43.6584, 7.2159),
    "LFSB": ("BSL", "Basel-Mulhouse", "France", 47.5900, 7.5299),
    "LGAV": ("ATH", "Athens", "Greece", 37.9364, 23.9445),
    "LGTS": ("SKG", "Thessaloniki", "Greece", 40.5197, 22.9709),
    "LIBD": ("BRI", "Bari", "Italy", 41.1389, 16.7606),
    "LICA": ("SUF", "Lamezia Terme", "Italy", 38.9054, 16.2423),
    "LICJ": ("PMO", "Palermo", "Italy", 38.1760, 13.0910),
    "LICC": ("CTA", "Catania", "Italy", 37.4668, 15.0664),
    "LIMC": ("MXP", "Milan Malpensa", "Italy", 45.6306, 8.7281),
    "LIPO": ("VBS", "Brescia", "Italy", 45.4289, 10.3306),
    "LIRA": ("CIA", "Rome Ciampino", "Italy", 41.7994, 12.5949),
    "LIRF": ("FCO", "Rome Fiumicino", "Italy", 41.8003, 12.2389),
    "LJMB": ("MBX", "Maribor", "Slovenia", 46.4799, 15.6861),
    "LKPR": ("PRG", "Prague", "Czech Republic", 50.1008, 14.2600),
    "LKTB": ("BRQ", "Brno", "Czech Republic", 49.1513, 16.6944),
    "LLBG": ("TLV", "Tel Aviv", "Israel", 32.0055, 34.8854),
    "LMML": ("MLA", "Malta", "Malta", 35.8575, 14.4775),
    "LRBV": ("GHV", "Brașov", "Romania", 45.7042, 25.5247),
    "LTFJ": ("SAW", "Istanbul Sabiha Gökçen", "Turkey", 40.8986, 29.3092),
    "LWSK": ("SKP", "Skopje", "North Macedonia", 41.9616, 21.6214),
    "OMAD": ("AZI", "Abu Dhabi", "United Arab Emirates", 24.4283, 54.4581),
    # Copenhagen & wider European/World network
    "EKCH": ("CPH", "Copenhagen", "Denmark", 55.6180, 12.6508),
    "EKBI": ("BLL", "Billund", "Denmark", 55.7403, 9.1518),
    "EKAH": ("AAR", "Aarhus", "Denmark", 56.3000, 10.6190),
    "EKYT": ("AAL", "Aalborg", "Denmark", 57.0928, 9.8492),
    "EKRN": ("RNN", "Bornholm", "Denmark", 55.0633, 14.7596),
    "EKSB": ("SGD", "Sønderborg", "Denmark", 54.9644, 9.7917),
    "EKVG": ("FAE", "Vágar", "Faroe Islands", 62.0636, -7.2772),
    "BGSF": ("SFJ", "Kangerlussuaq", "Greenland", 67.0122, -50.7116),
    "BGGH": ("GOH", "Nuuk", "Greenland", 64.1909, -51.6781),
    "ESSA": ("ARN", "Stockholm Arlanda", "Sweden", 59.6519, 17.9186),
    "ESGG": ("GOT", "Gothenburg", "Sweden", 57.6628, 12.2798),
    "ENBR": ("BGO", "Bergen", "Norway", 60.2934, 5.2181),
    "ENZV": ("SVG", "Stavanger", "Norway", 58.8767, 5.6378),
    "ENVA": ("TRD", "Trondheim", "Norway", 63.4578, 10.9240),
    "EFHK": ("HEL", "Helsinki", "Finland", 60.3172, 24.9633),
    "BIKF": ("KEF", "Reykjavík Keflavík", "Iceland", 63.9850, -22.6056),
    "EVRA": ("RIX", "Riga", "Latvia", 56.9236, 23.9711),
    "EYVI": ("VNO", "Vilnius", "Lithuania", 54.6341, 25.2858),
    "EETN": ("TLL", "Tallinn", "Estonia", 59.4133, 24.8328),
    "EGLL": ("LHR", "London Heathrow", "United Kingdom", 51.4700, -0.4543),
    "EGKK": ("LGW", "London Gatwick", "United Kingdom", 51.1537, -0.1821),
    "EGPH": ("EDI", "Edinburgh", "United Kingdom", 55.9508, -3.3615),
    "EHAM": ("AMS", "Amsterdam", "Netherlands", 52.3105, 4.7683),
    "LFPG": ("CDG", "Paris Charles de Gaulle", "France", 49.0097, 2.5479),
    "LFPO": ("ORY", "Paris Orly", "France", 48.7262, 2.3652),
    "EDDF": ("FRA", "Frankfurt", "Germany", 50.0379, 8.5622),
    "EDDB": ("BER", "Berlin", "Germany", 52.3667, 13.5033),
    "EDDH": ("HAM", "Hamburg", "Germany", 53.6304, 9.9882),
    "EDDL": ("DUS", "Düsseldorf", "Germany", 51.2895, 6.7668),
    "EDDS": ("STR", "Stuttgart", "Germany", 48.6899, 9.2220),
    "LSZH": ("ZRH", "Zurich", "Switzerland", 47.4582, 8.5555),
    "LSGG": ("GVA", "Geneva", "Switzerland", 46.2381, 6.1090),
    "LOWW": ("VIE", "Vienna", "Austria", 48.1103, 16.5697),
    "EPWA": ("WAW", "Warsaw Chopin", "Poland", 52.1657, 20.9671),
    "EPKK": ("KRK", "Kraków", "Poland", 50.0777, 19.7848),
    "EPGD": ("GDN", "Gdańsk", "Poland", 54.3776, 18.4662),
    "LHBP": ("BUD", "Budapest", "Hungary", 47.4369, 19.2556),
    "LIPZ": ("VCE", "Venice", "Italy", 45.5053, 12.3519),
    "LEMD": ("MAD", "Madrid", "Spain", 40.4983, -3.5676),
    "LEPA": ("PMI", "Palma de Mallorca", "Spain", 39.5517, 2.7388),
    "GCLP": ("LPA", "Gran Canaria", "Spain", 27.9319, -15.3866),
    "GCTS": ("TFS", "Tenerife South", "Spain", 28.0445, -16.5725),
    "LPPT": ("LIS", "Lisbon", "Portugal", 38.7742, -9.1342),
    "LGIR": ("HER", "Heraklion", "Greece", 35.3397, 25.1803),
    "LGRP": ("RHO", "Rhodes", "Greece", 36.4054, 28.0862),
    "LCLK": ("LCA", "Larnaca", "Cyprus", 34.8751, 33.6249),
    "LTFM": ("IST", "Istanbul", "Turkey", 41.2753, 28.7519),
    "LTAI": ("AYT", "Antalya", "Turkey", 36.8987, 30.8005),
    "LROP": ("OTP", "Bucharest", "Romania", 44.5711, 26.0850),
    "LJLJ": ("LJU", "Ljubljana", "Slovenia", 46.2237, 14.4576),
    "LYBE": ("BEG", "Belgrade", "Serbia", 44.8184, 20.3091),
    "OMDB": ("DXB", "Dubai", "United Arab Emirates", 25.2532, 55.3657),
    "OTHH": ("DOH", "Doha", "Qatar", 25.2731, 51.6081),
    "HECA": ("CAI", "Cairo", "Egypt", 30.1219, 31.4056),
    "HEGN": ("HRG", "Hurghada", "Egypt", 27.1783, 33.7994),
    "GMMX": ("RAK", "Marrakesh", "Morocco", 31.6069, -8.0363),
    "KJFK": ("JFK", "New York JFK", "United States", 40.6413, -73.7781),
    "KEWR": ("EWR", "Newark", "United States", 40.6895, -74.1745),
    "KORD": ("ORD", "Chicago", "United States", 41.9742, -87.9073),
    "KLAX": ("LAX", "Los Angeles", "United States", 33.9416, -118.4085),
    "KMIA": ("MIA", "Miami", "United States", 25.7959, -80.2870),
    "KIAD": ("IAD", "Washington Dulles", "United States", 38.9531, -77.4565),
    "KSEA": ("SEA", "Seattle", "United States", 47.4502, -122.3088),
    "CYYZ": ("YYZ", "Toronto", "Canada", 43.6777, -79.6248),
    "RJTT": ("HND", "Tokyo Haneda", "Japan", 35.5494, 139.7798),
    "RJAA": ("NRT", "Tokyo Narita", "Japan", 35.7720, 140.3929),
    "VTBS": ("BKK", "Bangkok", "Thailand", 13.6900, 100.7501),
    "ZBAA": ("PEK", "Beijing", "China", 40.0799, 116.6031),
    "ZSPD": ("PVG", "Shanghai", "China", 31.1443, 121.8083),
    "VIDP": ("DEL", "Delhi", "India", 28.5562, 77.1000),
    "WSSS": ("SIN", "Singapore", "Singapore", 1.3644, 103.9915),
    # Additional frequent live OpenSky European & regional airports
    "LOWG": ("GRZ", "Graz", "Austria", 46.9911, 15.4396),
    "LOWI": ("INN", "Innsbruck", "Austria", 47.2602, 11.3440),
    "LOWS": ("SZG", "Salzburg", "Austria", 47.7933, 13.0043),
    "LOWL": ("LNZ", "Linz", "Austria", 48.2332, 14.1875),
    "LOWK": ("KLU", "Klagenfurt", "Austria", 46.6425, 14.3377),
    "LHDC": ("DEB", "Debrecen", "Hungary", 47.4889, 21.6153),
    "LRCL": ("CLJ", "Cluj-Napoca", "Romania", 46.7852, 23.6862),
    "LRIA": ("IAS", "Iași", "Romania", 47.1802, 27.6206),
    "LRTR": ("TSR", "Timișoara", "Romania", 45.8099, 21.3379),
    "LBBG": ("BOJ", "Burgas", "Bulgaria", 42.5696, 27.5152),
    "LBWN": ("VAR", "Varna", "Bulgaria", 43.2321, 27.8251),
    "LDSP": ("SPU", "Split", "Croatia", 43.5389, 16.2980),
    "LDDU": ("DBV", "Dubrovnik", "Croatia", 42.5614, 18.2682),
    "LDZD": ("ZAD", "Zadar", "Croatia", 44.1083, 15.3467),
    "LQSA": ("SJJ", "Sarajevo", "Bosnia and Herzegovina", 43.8246, 18.3315),
    "LATI": ("TIA", "Tirana", "Albania", 41.4147, 19.7206),
    "LYPG": ("TGD", "Podgorica", "Montenegro", 42.3594, 19.2519),
    "LGKR": ("CFU", "Corfu", "Greece", 39.6019, 19.9117),
    "LGKO": ("KGS", "Kos", "Greece", 36.7933, 27.0917),
    "LGMK": ("JMK", "Mykonos", "Greece", 37.4351, 25.3481),
    "LGSR": ("JTR", "Santorini", "Greece", 36.3992, 25.4793),
    "LGSA": ("CHQ", "Chania", "Greece", 35.5317, 24.1497),
    "LIME": ("BGY", "Milan Bergamo", "Italy", 45.6739, 9.7042),
    "LIML": ("LIN", "Milan Linate", "Italy", 45.4451, 9.2767),
    "LIMF": ("TRN", "Turin", "Italy", 45.2008, 7.6496),
    "LIPE": ("BLQ", "Bologna", "Italy", 44.5354, 11.2887),
    "LIPX": ("VRN", "Verona", "Italy", 45.3957, 10.8885),
    "LIRP": ("PSA", "Pisa", "Italy", 43.6839, 10.3927),
    "LIRN": ("NAP", "Naples", "Italy", 40.8860, 14.2908),
    "LIBR": ("BDS", "Brindisi", "Italy", 40.6576, 17.9470),
    "LIEE": ("CAG", "Cagliari", "Italy", 39.2515, 9.0543),
    "LIEO": ("OLB", "Olbia", "Italy", 40.8987, 9.5176),
    "LEVC": ("VLC", "Valencia", "Spain", 39.4893, -0.4816),
    "LEZL": ("SVQ", "Seville", "Spain", 37.4180, -5.8931),
    "LEBB": ("BIO", "Bilbao", "Spain", 43.3011, -2.9106),
    "LEIB": ("IBZ", "Ibiza", "Spain", 38.8729, 1.3731),
    "GCFV": ("FUE", "Fuerteventura", "Spain", 28.4527, -13.8638),
    "GCRR": ("ACE", "Lanzarote", "Spain", 28.9455, -13.6052),
    "LPPR": ("OPO", "Porto", "Portugal", 41.2481, -8.6814),
    "LPFR": ("FAO", "Faro", "Portugal", 37.0144, -7.9659),
    "LPMA": ("FNC", "Madeira", "Portugal", 32.6979, -16.7745),
    "LFLL": ("LYS", "Lyon", "France", 45.7256, 5.0811),
    "LFML": ("MRS", "Marseille", "France", 43.4393, 5.2214),
    "LFBD": ("BOD", "Bordeaux", "France", 44.8283, -0.7156),
    "LFBO": ("TLS", "Toulouse", "France", 43.6291, 1.3638),
    "LFRS": ("NTE", "Nantes", "France", 47.1532, -1.6107),
    "LFOB": ("BVA", "Paris Beauvais", "France", 49.4544, 2.1128),
    "EDDK": ("CGN", "Cologne Bonn", "Germany", 50.8659, 7.1427),
    "EDDN": ("NUE", "Nuremberg", "Germany", 49.4987, 11.0669),
    "EDDV": ("HAJ", "Hannover", "Germany", 52.4611, 9.6851),
    "EDLW": ("DTM", "Dortmund", "Germany", 51.5183, 7.6122),
    "EDJA": ("FMM", "Memmingen", "Germany", 47.9888, 10.2395),
    "EDSB": ("FKB", "Karlsruhe/Baden", "Germany", 48.7794, 8.0805),
    "EHEH": ("EIN", "Eindhoven", "Netherlands", 51.4501, 5.3745),
    "EHRD": ("RTM", "Rotterdam", "Netherlands", 51.9569, 4.4372),
    "ELLX": ("LUX", "Luxembourg", "Luxembourg", 49.6233, 6.2044),
    "EGBB": ("BHX", "Birmingham", "United Kingdom", 52.4539, -1.7480),
    "EGGD": ("BRS", "Bristol", "United Kingdom", 51.3827, -2.7191),
    "EGPF": ("GLA", "Glasgow", "United Kingdom", 55.8719, -4.4331),
    "EGPK": ("PIK", "Glasgow Prestwick", "United Kingdom", 55.5094, -4.5867),
    "EGNX": ("EMA", "East Midlands", "United Kingdom", 52.8311, -1.3281),
    "EGGP": ("LPL", "Liverpool", "United Kingdom", 53.3336, -2.8497),
    "EGNM": ("LBA", "Leeds Bradford", "United Kingdom", 53.8659, -1.6606),
    "EGNT": ("NCL", "Newcastle", "United Kingdom", 55.0375, -1.6917),
    "EINN": ("SNN", "Shannon", "Ireland", 52.7020, -8.9248),
    "EICK": ("ORK", "Cork", "Ireland", 51.8413, -8.4911),
    "ESMS": ("MMX", "Malmö", "Sweden", 55.5363, 13.3762),
    "ESKN": ("NYO", "Stockholm Skavsta", "Sweden", 58.7886, 16.9122),
    "ENTC": ("TOS", "Tromsø", "Norway", 69.6833, 18.9189),
    "ENTO": ("TRF", "Sandefjord Torp", "Norway", 59.1867, 10.2586),
    "EPKT": ("KTW", "Katowice", "Poland", 50.4743, 19.0800),
    "EPWR": ("WRO", "Wrocław", "Poland", 51.1027, 16.8858),
    "EPPO": ("POZ", "Poznań", "Poland", 52.4210, 16.8263),
    "EYKA": ("KUN", "Kaunas", "Lithuania", 54.9639, 24.0848),
    "LTBJ": ("ADB", "Izmir", "Turkey", 38.2924, 27.1570),
    "LTAC": ("ESB", "Ankara", "Turkey", 40.1281, 32.9951),
    "OMAA": ("AUH", "Abu Dhabi", "United Arab Emirates", 24.4330, 54.6511),
    "OJAI": ("AMM", "Amman", "Jordan", 31.7226, 35.9932),
    "LUKK": ("RMO", "Chișinău", "Moldova", 46.9277, 28.9310),
    "UGTB": ("TBS", "Tbilisi", "Georgia", 41.6692, 44.9547),
    "UGKO": ("KUT", "Kutaisi", "Georgia", 42.1766, 42.4826),
    "UDYZ": ("EVN", "Yerevan", "Armenia", 40.1473, 44.3959),
    "UBBB": ("GYD", "Baku", "Azerbaijan", 40.4675, 50.0467),
    # Additional Bratislava (bts.aero) scheduled & charter destinations
    "HTZA": ("ZNZ", "Zanzibar", "Tanzania", -6.2220, 39.2249),
    "LICT": ("TPS", "Trapani", "Italy", 37.9114, 12.4880),
    "HEMA": ("RMF", "Marsa Alam", "Egypt", 25.5571, 34.5837),
    "HESH": ("SSH", "Sharm El Sheikh", "Egypt", 27.9773, 34.3950),
    "GMAD": ("AGA", "Agadir", "Morocco", 30.3250, -9.4131),
    "LQTZ": ("TZL", "Tuzla", "Bosnia and Herzegovina", 44.4587, 18.7248),
    "LTBS": ("DLM", "Dalaman", "Turkey", 36.7131, 28.7925),
    "LTFE": ("BJV", "Bodrum", "Turkey", 37.2506, 27.6643),
    "DTMB": ("MIR", "Monastir", "Tunisia", 35.7581, 10.7547),
    "DTTJ": ("DJE", "Djerba", "Tunisia", 33.8750, 10.7755),
    "OOSA": ("SLL", "Salalah", "Oman", 17.0387, 54.0913),
    "OOMS": ("MCT", "Muscat", "Oman", 23.5933, 58.2844),
    "OBBI": ("BAH", "Bahrain", "Bahrain", 26.2708, 50.6336),
    "VTSP": ("HKT", "Phuket", "Thailand", 8.1132, 98.3169),
    "FIMP": ("MRU", "Mauritius", "Mauritius", -20.4302, 57.6836),
    "VVPQ": ("PQC", "Phu Quoc", "Vietnam", 10.1698, 103.9931),
    "MDPC": ("PUJ", "Punta Cana", "Dominican Republic", 18.5674, -68.3634),
    "MUHG": ("HOG", "Holguín", "Cuba", 20.7856, -76.3151),
}

BOARD_CITY_TO_ICAO: dict[str, str] = {
    "ZANZIBAR": "HTZA",
    "KOSICE": "LZKZ",
    "POPRAD": "LZTT",
    "BARCELONA": "LEBL",
    "BASEL MULHOUSE FREIBURG": "LFSB",
    "BASEL MULHOUSE": "LFSB",
    "BASEL": "LFSB",
    "WARSAW MODLIN": "EPMO",
    "WARSAW CHOPIN": "EPWA",
    "WARSAW": "EPWA",
    "MANCHESTER": "EGCC",
    "TRAPANI": "LICT",
    "LONDON LUTON": "EGGW",
    "LONDON STANSTED": "EGSS",
    "LONDON GATWICK": "EGKK",
    "LONDON HEATHROW": "EGLL",
    "LEEDS BRADFORD": "EGNM",
    "LEEDS": "EGNM",
    "EDINBURGH": "EGPH",
    "BIRMINGHAM": "EGBB",
    "DUBLIN": "EIDW",
    "MALTA": "LMML",
    "VARNA": "LBWN",
    "BURGAS": "LBBG",
    "SOFIA": "LBSF",
    "MILAN MALPENSA": "LIMC",
    "MILAN BERGAMO": "LIME",
    "MILAN LINATE": "LIML",
    "BRUSSELS CHARLEROI": "EBCI",
    "BRUSSELS": "EBBR",
    "ISTANBUL SABIHA GOKCEN": "LTFJ",
    "ISTANBUL": "LTFM",
    "ANTALYA": "LTAI",
    "DALAMAN": "LTBS",
    "BODRUM": "LTFE",
    "IZMIR": "LTBJ",
    "MARSA ALAM": "HEMA",
    "HURGHADA": "HEGN",
    "SHARM EL SHEIKH": "HESH",
    "CAIRO": "HECA",
    "ROME CIAMPINO": "LIRA",
    "ROME FIUMICINO": "LIRF",
    "BARI": "LIBD",
    "BRINDISI": "LIBR",
    "NAPLES": "LIRN",
    "PALERMO": "LICJ",
    "CATANIA": "LICC",
    "LAMEZIA TERME": "LICA",
    "TURIN": "LIMF",
    "BOLOGNA": "LIPE",
    "VENICE": "LIPZ",
    "PISA": "LIRP",
    "CAGLIARI": "LIEE",
    "OLBIA": "LIEO",
    "BERLIN": "EDDB",
    "FRANKFURT": "EDDF",
    "MUNICH": "EDDM",
    "DORTMUND": "EDLW",
    "MEMMINGEN": "EDJA",
    "MALAGA": "LEMG",
    "ALICANTE": "LEAL",
    "MADRID": "LEMD",
    "PALMA DE MALLORCA": "LEPA",
    "PALMA": "LEPA",
    "LANZAROTE": "GCRR",
    "TENERIFE": "GCTS",
    "GRAN CANARIA": "GCLP",
    "IBIZA": "LEIB",
    "VALENCIA": "LEVC",
    "AGADIR": "GMAD",
    "MARRAKESH": "GMMX",
    "TEL AVIV": "LLBG",
    "PAPHOS": "LCPH",
    "LARNACA": "LCLK",
    "TIRANA": "LATI",
    "PRISTINA": "BKPR",
    "ATHENS": "LGAV",
    "THESSALONIKI": "LGTS",
    "HERAKLION": "LGIR",
    "RHODES": "LGRP",
    "CORFU": "LGKR",
    "KOS": "LGKO",
    "CHQ": "LGSA",
    "CHANIA": "LGSA",
    "SKOPJE": "LWSK",
    "OSLO": "ENGM",
    "STOCKHOLM": "ESSA",
    "COPENHAGEN": "EKCH",
    "CHISINAU": "LUKK",
    "EINDHOVEN": "EHEH",
    "AMSTERDAM": "EHAM",
    "KUTAISI": "UGKO",
    "TBILISI": "UGTB",
    "YEREVAN": "UDYZ",
    "BAKU": "UBBB",
    "TUZLA": "LQTZ",
    "SARAJEVO": "LQSA",
    "PODGORICA": "LYPG",
    "ZADAR": "LDZD",
    "SPLIT": "LDSP",
    "DUBROVNIK": "LDDU",
    "ZAGREB": "LDZA",
    "PULA": "LDPL",
    "NICE": "LFMN",
    "PARIS": "LFPG",
    "PARIS BEAUVAIS": "LFOB",
    "PRAGUE": "LKPR",
    "BRNO": "LKTB",
    "VIENNA": "LOWW",
    "BUDAPEST": "LHBP",
    "BUCHAREST": "LROP",
    "CLUJ NAPOCA": "LRCL",
    "DUBAI": "OMDB",
    "ABU DHABI": "OMAA",
    "DOHA": "OTHH",
    "SALALAH": "OOSA",
    "MUSCAT": "OOMS",
    "BAHRAIN": "OBBI",
    "MONASTIR": "DTMB",
    "DJERBA": "DTTJ",
    "PHUKET": "VTSP",
    "MAURITIUS": "FIMP",
    "PHU QUOC": "VVPQ",
    "PUNTA CANA": "MDPC",
    "HOLGUIN": "MUHG",
}

IATA_AIRLINES: dict[str, str] = {
    "FR": "Ryanair",
    "RR": "Ryanair Sun",
    "RK": "Ryanair UK",
    "W6": "Wizz Air Hungary",
    "W4": "Wizz Air Malta",
    "W9": "Wizz Air UK",
    "6D": "Smartwings Slovakia",
    "QS": "Smartwings",
    "PC": "Pegasus Airlines",
    "QU": "Skyline Express",
    "LB": "Bul Air",
    "SM": "Air Cairo",
    "TK": "Turkish Airlines",
    "OS": "Austrian",
    "LH": "Lufthansa",
    "LO": "LOT Polish Airlines",
    "U2": "easyJet",
    "BA": "British Airways",
    "AF": "Air France",
    "KL": "KLM",
    "SK": "SAS",
    "DY": "Norwegian",
    "A3": "Aegean",
    "VY": "Vueling",
    "EW": "Eurowings",
    "QR": "Qatar Airways",
    "EK": "Emirates",
    "FZ": "flydubai",
}

AIRPORTS: dict[str, tuple[str, str]] = {
    icao: (city, country) for icao, (_, city, country, _, _) in AIRPORT_DETAILS.items()
}

AIRLINES: dict[str, str] = {
    "RYR": "Ryanair", "RUK": "Ryanair UK", "WZZ": "Wizz Air", "WMT": "Wizz Air Malta",
    "PGT": "Pegasus Airlines", "MSC": "Air Cairo", "TVQ": "Smartwings Slovakia", "TVS": "Smartwings",
    "BCS": "European Air Transport (DHL)", "SSG": "Slovak Government Flying Service", "AME": "Spanish Air Force",
    "SAS": "SAS", "SZS": "SAS Connect", "NOZ": "Norwegian", "NSZ": "Norwegian", "NAX": "Norwegian",
    "EZY": "easyJet", "EJU": "easyJet Europe", "EZS": "easyJet Switzerland", "DLH": "Lufthansa", "KLM": "KLM",
    "AFR": "Air France", "BAW": "British Airways", "FIN": "Finnair", "ICE": "Icelandair", "AUA": "Austrian",
    "SWR": "Swiss", "BEL": "Brussels Airlines", "IBE": "Iberia", "VLG": "Vueling", "TAP": "TAP Air Portugal",
    "AEE": "Aegean", "EWG": "Eurowings", "BTI": "airBaltic", "DTR": "DAT", "WIF": "Widerøe",
    "TRA": "Transavia", "TVF": "Transavia France", "UAL": "United Airlines", "DAL": "Delta",
    "GRL": "Air Greenland", "FLI": "Atlantic Airways", "THY": "Turkish Airlines", "UAE": "Emirates",
    "QTR": "Qatar Airways", "LOT": "LOT Polish Airlines", "ETD": "Etihad", "SIA": "Singapore Airlines",
    "THA": "Thai Airways", "CCA": "Air China", "AIC": "Air India", "SXS": "SunExpress", "CSA": "Czech Airlines",
    "UPS": "UPS Airlines", "FDX": "FedEx Express", "TAY": "ASL Airlines", "BOX": "AeroLogic", "CLX": "Cargolux",
}

SCHENGEN = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Czech Republic", "Denmark", "Estonia", "Finland", "France",
    "Germany", "Greece", "Hungary", "Iceland", "Italy", "Latvia", "Liechtenstein", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Norway", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain",
    "Sweden", "Switzerland",
}

SIMULATED = ("gate", "belt", "status", "delay_minutes", "boarding_start", "boarding_end")


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class FlightConverter:
    def __init__(self, places: PlaceService, tz: tzinfo, profile: AirportProfile = BRATISLAVA):
        self.tz, self.profile = tz, profile
        map_gates = {p.name.lower(): p for p in places.search(category="gate")}
        if profile.gates_from_map:
            self.schengen_gates = [(p.name, p.id) for p in places.gates(schengen=True)]
            self.other_gates = [(p.name, p.id) for p in places.gates(schengen=False)]
        else:
            def link(label: str) -> tuple[str, str | None]:
                place = map_gates.get(f"gate {label}".lower()) or map_gates.get(label.lower())
                return f"Gate {label}", place.id if place else None
            self.schengen_gates = [link(g) for g in profile.gates_schengen]
            self.other_gates = [link(g) for g in profile.gates_non_schengen]
        self.belts = places.belts() if profile.belts_from_map else []
        self.gates_by_number = {int(p.number): p for p in places.search(category="gate")
                                if p.number and p.number.isdigit()}

    @staticmethod
    def airport(icao: str | None) -> tuple[str, str]:
        if not icao:
            return "Unknown", "Unknown"
        return AIRPORTS.get(icao, (icao, "Unknown"))

    def airport_full(self, icao: str | None, fallback_seed: int = 0) -> tuple[str, str, str, float, float]:
        if icao and icao in AIRPORT_DETAILS:
            return AIRPORT_DETAILS[icao]
        # Deterministic realistic European partner fallback when OpenSky candidate is null/unlisted
        fallback_icaos = ("EGSS", "EDDM", "LEBL", "LIRF", "LGAV", "LKPR", "EIDW", "EHAM")
        chosen = fallback_icaos[abs(fallback_seed) % len(fallback_icaos)]
        if chosen == self.profile.icao:
            chosen = "EDDF"
        if not icao:
            return AIRPORT_DETAILS[chosen]
        clean_iata = re.sub(r"[^A-Z0-9]", "", icao.upper())[:3] or "EUR"
        _, _, _, flat, flon = AIRPORT_DETAILS[chosen]
        return clean_iata, icao, "Unknown", flat, flon

    @staticmethod
    def airline(callsign: str) -> str:
        match = re.match(r"^([A-Z]{3})\d", callsign)
        if not match:
            return "Private"
        return AIRLINES.get(match.group(1), f"Other ({match.group(1)})")

    @staticmethod
    def _rng(key: str) -> random.Random:
        return random.Random(int(hashlib.md5(key.encode()).hexdigest()[:8], 16))

    @staticmethod
    def _plan(rng: random.Random) -> tuple[bool, int]:
        roll = rng.random()
        if roll < 0.05:
            return True, 0
        return False, (rng.choice([10, 15, 20, 30, 45, 60, 90]) if roll < 0.25 else 0)

    def convert(self, raw: dict[str, Any], now: datetime | None = None, shift_to_today: bool = True) -> dict[str, Any]:
        now = now or datetime.now(self.tz)
        shift = timedelta(0)
        if shift_to_today and raw.get("query", {}).get("begin"):
            source_day = datetime.fromtimestamp(raw["query"]["begin"], tz=timezone.utc).date()
            shift = timedelta(days=(now.date() - source_day).days)

        home_iata, _, _, home_lat, home_lon = AIRPORT_DETAILS.get(
            self.profile.icao,
            (self.profile.iata, self.profile.city, "Unknown", self.profile.lat, self.profile.lon)
        )

        flights, seen = [], {}
        for kind, key, ts_field, other_field in (
            ("departure", "departures", "firstSeen", "estArrivalAirport"),
            ("arrival", "arrivals", "lastSeen", "estDepartureAirport"),
        ):
            for idx, movement in enumerate(raw.get(key, [])):
                callsign = (movement.get("callsign") or "").strip()
                other = movement.get(other_field)
                if not callsign or movement.get(ts_field) is None or other == self.profile.icao:
                    continue
                seen[callsign] = seen.get(callsign, 0) + 1
                flight_id = callsign if seen[callsign] == 1 else f"{callsign}-{seen[callsign]}"
                when = (datetime.fromtimestamp(movement[ts_field], tz=timezone.utc).astimezone(self.tz) + shift)
                when = when.replace(second=0, microsecond=0)
                rng = self._rng(f"{flight_id}-{kind}")
                city, country = self.airport(other)
                other_iata, resolved_city, resolved_country, other_lat, other_lon = self.airport_full(other, idx)
                if city == "Unknown":
                    city, country = resolved_city, resolved_country

                schengen = None if country == "Unknown" else country in SCHENGEN
                cancelled, delay = self._plan(rng) if shift_to_today else (False, 0)

                if kind == "departure":
                    orig_iata, dest_iata = home_iata, other_iata
                    orig_lat, orig_lon = home_lat, home_lon
                    dest_lat, dest_lon = other_lat, other_lon
                else:
                    orig_iata, dest_iata = other_iata, home_iata
                    orig_lat, orig_lon = other_lat, other_lon
                    dest_lat, dest_lon = home_lat, home_lon

                dist_km = _haversine_km(orig_lat, orig_lon, dest_lat, dest_lon)
                est_dur_min = max(35, int(round((dist_km / 845.0) * 60.0 + 22.0)))
                first_seen = movement.get("firstSeen")
                last_seen = movement.get("lastSeen")
                raw_dur_min = (int(last_seen - first_seen) // 60) if (first_seen and last_seen and last_seen > first_seen) else 0
                duration_min = raw_dur_min if (25 <= raw_dur_min <= est_dur_min * 2) else est_dur_min

                flight: dict[str, Any] = {
                    "flight_id": flight_id, "type": kind, "airline": self.airline(callsign),
                    "origin": self.profile.city if kind == "departure" else city,
                    "destination": city if kind == "departure" else self.profile.city,
                    "country": country, "schengen": schengen,
                    "scheduled": when.isoformat(), "status": "cancelled" if cancelled else "scheduled",
                    "delay_minutes": delay,
                    "simulated_fields": list(SIMULATED), "icao24": movement.get("icao24"),
                    "other_airport_icao": other,
                    "home_airport_icao": self.profile.icao,
                    "home_airport_iata": home_iata,
                    "other_airport_iata": other_iata,
                    "origin_iata": orig_iata,
                    "destination_iata": dest_iata,
                    "origin_lat": orig_lat,
                    "origin_lon": orig_lon,
                    "destination_lat": dest_lat,
                    "destination_lon": dest_lon,
                    "duration_minutes": duration_min,
                }
                if kind == "departure":
                    pool = self.other_gates if schengen is False else self.schengen_gates
                    if pool:
                        label, place_id = rng.choice(pool)
                        flight.update(gate=label, gate_place_id=place_id)
                    expected = when + timedelta(minutes=delay)
                    flight["boarding_start"] = (expected - timedelta(minutes=BOARDING_OPENS_MIN)).isoformat()
                    flight["boarding_end"] = (expected - timedelta(minutes=BOARDING_CLOSES_MIN)).isoformat()
                elif self.belts:
                    belt = rng.choice(self.belts)
                    label = belt.name.split(" (")[0] + " " + belt.id.rsplit("_", 1)[-1].upper()
                    flight.update(belt=label, belt_place_id=belt.id)
                flights.append(flight)

        flights.sort(key=lambda f: f["scheduled"])
        return {
            "airport": {"icao": self.profile.icao, "iata": self.profile.iata, "city": self.profile.city},
            "generated_at": now.isoformat(timespec="seconds"),
            "source": "opensky",
            "simulated": list(SIMULATED),
            "flights": flights,
        }

    @staticmethod
    def _normalize_city_key(text: str) -> str:
        cleaned = re.sub(r"[^A-Z0-9]+", " ", text.upper()).strip()
        return " ".join(cleaned.split())

    def _resolve_board_airport(self, raw_city: str, seed: int = 0) -> tuple[str, str, str, str, float, float]:
        norm = self._normalize_city_key(raw_city)
        icao = BOARD_CITY_TO_ICAO.get(norm)
        if not icao:
            for key, cand_icao in BOARD_CITY_TO_ICAO.items():
                if norm.startswith(key) or key.startswith(norm):
                    icao = cand_icao
                    break
        if not icao:
            first_word = norm.split()[0] if norm else ""
            for cand_icao, (_, city, _, _, _) in AIRPORT_DETAILS.items():
                city_norm = self._normalize_city_key(city)
                if city_norm == norm or (first_word and city_norm.startswith(first_word)):
                    icao = cand_icao
                    break
        if icao and icao in AIRPORT_DETAILS:
            iata, city, country, lat, lon = AIRPORT_DETAILS[icao]
            return icao, iata, city, country, lat, lon
        iata, _, country, lat, lon = self.airport_full(None, seed)
        pretty = raw_city.replace("-", " ").title().strip() or "Destination"
        raw_iata = re.sub(r"[^A-Z]", "", norm)[:3] or iata
        return "ZZZZ", raw_iata, pretty, country, lat, lon

    @staticmethod
    def _resolve_board_airline(flight_id: str, raw_airline: str) -> str:
        clean = raw_airline.strip()
        if clean == "Smartwings Slovensko":
            return "Smartwings Slovakia"
        if clean:
            return clean
        prefix = re.sub(r"[^A-Z0-9]", "", flight_id.upper())[:2]
        return IATA_AIRLINES.get(prefix, "Unknown")

    def from_board(self, rows: list[BoardRow], now: datetime) -> list[dict[str, Any]]:
        home_iata, _, _, home_lat, home_lon = AIRPORT_DETAILS.get(
            self.profile.icao,
            (self.profile.iata, self.profile.city, "Unknown", self.profile.lat, self.profile.lon),
        )
        flights: list[dict[str, Any]] = []
        prev_by_kind: dict[str, datetime] = {}
        day_by_kind: dict[str, Any] = {}
        seen_ids: dict[str, int] = {}

        for idx, row in enumerate(rows):
            kind = getattr(row, "kind", "departure") or "departure"
            day = day_by_kind.setdefault(kind, now.date())
            previous = prev_by_kind.get(kind)

            hh, mm = map(int, row.scheduled.split(":"))
            when = datetime(day.year, day.month, day.day, hh, mm, tzinfo=self.tz)
            if previous and when < previous - timedelta(hours=6):
                day = day + timedelta(days=1)
                day_by_kind[kind] = day
                when += timedelta(days=1)
            prev_by_kind[kind] = when

            expected = when
            if row.expected:
                eh, em = map(int, row.expected.split(":"))
                expected = when.replace(hour=eh, minute=em)
                if expected < when - timedelta(hours=6):
                    expected += timedelta(days=1)
            delay = max(0, int((expected - when).total_seconds() // 60))
            status = map_status(row.raw_status)

            other_icao, other_iata, city, country, other_lat, other_lon = self._resolve_board_airport(
                row.destination, idx
            )
            airline = self._resolve_board_airline(row.flight_id, row.airline)
            schengen = None if country == "Unknown" else country in SCHENGEN

            seen_ids[row.flight_id] = seen_ids.get(row.flight_id, 0) + 1
            unique_flight_id = row.flight_id if seen_ids[row.flight_id] == 1 else f"{row.flight_id}-{seen_ids[row.flight_id]}"

            if kind == "departure":
                origin_city, dest_city = self.profile.city, city
                orig_iata, dest_iata = home_iata, other_iata
                orig_lat, orig_lon = home_lat, home_lon
                dest_lat, dest_lon = other_lat, other_lon
            else:
                origin_city, dest_city = city, self.profile.city
                orig_iata, dest_iata = other_iata, home_iata
                orig_lat, orig_lon = other_lat, other_lon
                dest_lat, dest_lon = home_lat, home_lon

            dist_km = _haversine_km(orig_lat, orig_lon, dest_lat, dest_lon)
            duration_min = max(35, int(round((dist_km / 845.0) * 60.0 + 22.0)))

            gate = self.gates_by_number.get(row.gate) if (kind == "departure" and row.gate) else None
            flight_entry: dict[str, Any] = {
                "flight_id": unique_flight_id,
                "type": kind,
                "airline": airline,
                "origin": origin_city,
                "destination": dest_city,
                "country": country,
                "schengen": schengen,
                "scheduled": when.isoformat(),
                "delay_minutes": delay,
                "status": status or "scheduled",
                "live_status": status is not None,
                "board_status": row.raw_status,
                "other_airport_icao": None if other_icao == "ZZZZ" else other_icao,
                "home_airport_icao": self.profile.icao,
                "home_airport_iata": home_iata,
                "other_airport_iata": other_iata,
                "origin_iata": orig_iata,
                "destination_iata": dest_iata,
                "origin_lat": orig_lat,
                "origin_lon": orig_lon,
                "destination_lat": dest_lat,
                "destination_lon": dest_lon,
                "duration_minutes": duration_min,
            }

            if kind == "departure":
                flight_entry.update(
                    gate=f"Gate {row.gate}" if row.gate else None,
                    gate_place_id=gate.id if gate else None,
                    boarding_start=(expected - timedelta(minutes=BOARDING_OPENS_MIN)).isoformat(),
                    boarding_end=(expected - timedelta(minutes=BOARDING_CLOSES_MIN)).isoformat(),
                    simulated_fields=["boarding_start", "boarding_end"] + ([] if status else ["status"]),
                )
            else:
                rng = self._rng(f"{unique_flight_id}-arrival")
                if self.belts:
                    belt = rng.choice(self.belts)
                    belt_label = belt.name.split(" (")[0] + " " + belt.id.rsplit("_", 1)[-1].upper()
                    flight_entry.update(belt=belt_label, belt_place_id=belt.id)
                flight_entry["simulated_fields"] = ["belt"] + ([] if status else ["status"])

            flights.append(flight_entry)
        return flights
