"""Where each line goes on the 2025 PDFs. Values are field names, and "name/state" means a checkbox."""


def run(prefix, first, names):
    return {n: f"{prefix}{i}" for i, n in enumerate(names.split(), first) if n != "-"}


def yes_no(prefix, first, names):
    out = {}
    for i, n in enumerate(names.split(), first):
        out.update({f"{n}_yes": f"{prefix}{i}/1", f"{n}_no": f"{prefix}{i}/2"})
    return out


F1120 = {
    "begin": "f1_1", "end": "f1_2", "end_year": "f1_3", "name": "f1_4", "street": "f1_5", "room": "f1_6", "city": "f1_7", "state": "f1_8", "country": "f1_9", "zip": "f1_10",
    "ein": "f1_11", "formed": "f1_12", "assets": "f1_13", "holding_company": "c1_3/1", "personal_service": "c1_4/1",
    "initial": "c1_6/1", "name_change": "c1_8/1", "address_change": "c1_9/1",
    **run("f1_", 14, "1a 1b 1c 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29a 29b 29c 30 31 32 33 34 35 36 37a 37b routing"),
    "checking": "c1_11/1", "savings": "c1_11/2", "account": "f1_57", "title": "f1_58",
    "C20": "f2_64", "C23": "f2_73",
    **run("f3_", 1, "J1a - - - - - - - J2 J3 J4 - - - - - - J6 J7 J8 - - - - - - - - J10 J11a - - J12 J13 J14 - - J17 J18 J19 - - - - J21 - - J23"),
    "cash": "c4_1/1", "accrual": "c4_1/2", "K2a": "f4_2", "K2b": "f4_3", "K2c": "f4_4", **yes_no("c4_", 2, "K3 K4a K4b K5a K5b K6 K7"),
    "K9": "f4_34", "K10": "f4_35", "K12": "f4_36", "K13": "f5_1",
    **yes_no("c5_", 1, "K13 K14 K15a K15b K16 K17 K18 K19 K20 K21 K22 K23 K24 K25 K26 K27 K28 K29a K29b K29c K30a K30b K30c K31"),
}

F1125A = {"name": "f1_1", "ein": "f1_2", "1": "f1_3", "2": "f1_5", "3": "f1_7", "4": "f1_9", "5": "f1_11", "6": "f1_13", "7": "f1_15", "8": "f1_17",
          "cost": "c1_1/Yes", "263a_no": "c1_9/No", "changed_no": "c1_10/No"}

F1120SG = {"name": "f1_1_0_", "ein": "f1_3_0_"}
for _i, _r in enumerate(((32, 33, 34, 38), (39, 40, 41, 45), (46, 47, 48, 52), (53, 54, 55, 59), (85, 86, 87, 90))):
    F1120SG.update({f"p{_i}_{_k}": f"f1_{_n}_0_" for _k, _n in zip(("name", "ssn", "country", "percent"), _r)})

F1120SPH = {"name": "f1_1", "ein": "f1_2", **run("f1_", 3, "1 2 3 4 5 6 7 8a 8b 8c 9 10 11 12 13 14a 14b 14c 15a 15b 15c 16 17 18a 18b 18c 19a 19b 19c 20 21 22 23 24 25 26"), "total_common": "f2_22"}
for _i in range(5):
    F1120SPH.update({f"p{_i}_name": f"f2_{1 + 4 * _i}", f"p{_i}_address": f"f2_{2 + 4 * _i}", f"p{_i}_percent": f"f2_{4 + 4 * _i}"})

F4562 = {"name": "f1_1", "activity": "f1_2", "ein": "f1_3", "43": "f3_13", "44": "f3_14"}
for _i in range(2):
    F4562.update({f"r{_i}_{_k}": f"f3_{1 + 6 * _i + _j}" for _j, _k in enumerate(("what", "begins", "cost", "section", "period", "amount"))})

B, G = "100 Book Form ", "100 Book Form  "        # the state's own field names; some have two spaces


def side_3(names):
    """Yes/No questions on Side 3, where state 0 is Yes and 1 is No."""
    out = {}
    for letter, field in names.items():
        out.update({f"{letter}_yes": f"{field}/0", f"{letter}_no": f"{field}/1"})
    return out


F100 = {
    "begin": B + "1000", "end": B + "1001", "name": B + "1002", "ca_number": B + "1003", "ein": B + "1004", "sos_number": B + "1006", "street": B + "1007",
    "city": B + "1009", "state": B + "1010", "zip": B + "1011", "B1_no": B + "1021 RB/1", "B4_no": B + "1025 RB/1",
    "C1_no": B + "1026 RB/No", "C2_no": B + "1027 RB/No", "C3_no": B + "1028 RB/No",
    **run(B, 1029, "1 2 3 4 5 6 7 8 9"), **run(B, 2038, "10 11 12 13 14 15 16 17 18 19 20 21 22 rate 23"),
    **run(B, 2059, "26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 43"), "checking": B + "2078 RB/0", "savings": B + "2078 RB/1", "routing": B + "2077", "account": B + "2079",
    "45": B + "2081", "E_no": B + "2083 RB/1", "F_code": B + "2084", "F_activity": B + "2085", "F_product": B + "2086",
    "G_date": B + "2087", "G_state": B + "2088", "G_country": B + "2089", "H": B + "3090",
    **side_3({"I": B + "3091a RB", "J": B + "3091 RB", "L1": G + "3100 RB", "L2": G + "3101 RB", "L3": G + "3102 RB", "M": G + "3104 RB", "N": G + "3105 RB", "S": G + "3114 RB",
              "T": G + "3116 RB", "U": G + "3117 RB", "V1": G + "3118 RB", "W": G + "3119 RB", "X": G + "3121 RB", "Y": G + "3123 RB", "AA": G + "3125 RB", "BB": G + "3126 RB",
              "CC": G + "3127 RB", "DD1": G + "3128 RB"}),
    "L_country": G + "3103", "P_in": B + "3107 RB/0", "P_out": B + "3107 RB/1", "Q": G + "3110", "R_cash": G + "3111/0", "R_accrual": G + "3111/1",
    "Z_na": B + "3124 RB/0", "Z_yes": B + "3124 RB/1", "Z_no": B + "3124 RB/2", "DD_date": G + "3129", "DD_amount": G + "3130", "title": G + "3131", "phone": G + "3134", "email": G + "3133",
    "A0_what": B + "4141", "A0_to": B + "4142", "A0_total": B + "4143", "A0_back": B + "4144", "A1_what": B + "4145", "A1_to": B + "4146", "A1_total": B + "4147", "A1_back": B + "4148",
    "A_total": B + "4149", "A_back": B + "4150",
}

Q = "3805Q Form "
F3805Q = {"name": Q + "1001", "ca_number": Q + "1002", "c_corp": Q + "1003 RB/0", "ein": Q + "1007", **run(Q, 1009, "I1 I2 I3 I4a I4b I4c I5 I6 II1"),
          "new_sic": Q + "1057", "new_type": Q + "1058", "new_loss": Q + "1059", "new_left": Q + "1060", "III1": Q + "2077", "III2": Q + "2078", "III3": Q + "2079", "IV1": Q + "2080"}
for _i in range(4):
    F3805Q.update({f"r{_i}_{_k}": f"{Q}{1018 + 8 * _i + _j}" for _j, _k in enumerate(("year", "sic", "type", "original", "had", "used", "balance", "left"))})

MAPS = {"f1120": F1120, "f1125a": F1125A, "f1120sg": F1120SG, "f1120sph": F1120SPH, "f4562": F4562, "100": F100, "3805q": F3805Q}
