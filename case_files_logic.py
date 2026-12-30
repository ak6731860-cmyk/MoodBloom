"""Mystery Club — "Sach-Jhooth" logic cases.

Each puzzle is verified by brute force when this module is imported: exactly one suspect can be
the culprit under the stated rule, otherwise import fails (so a broken puzzle can never ship).
"""
import itertools

RULES = {
    1: "Niyam: chaaron bayano me se sirf EK sach hai, teen jhooth.",
    2: "Niyam: chaaron bayano me se theek DO sach hain, do jhooth.",
    3: "Niyam: chaaron me se sirf EK jhooth bol raha hai, teen sach bol rahe hain.",
}

# (title, story, "object verb" for 'did', ((name, 'm'|'f') x4), rule, statements [(kind, person)] x4)
RAW = [
    ("Birthday Ka Phoota Balloon", "Birthday party me sabse bada balloon phoot gaya aur bachche ro pade.", "balloon phoda",
     (("Rahul", "m"), ("Simran", "f"), ("Tushar", "m"), ("Uma", "f")), 1,
     [("did", 2), ("truth", 3), ("truth", 1), ("liar", 0)]),
    ("Pooja Thali Ka Laddoo", "Aarti se pehle pooja thali ka prasad ka laddoo kisi ne chakh liya.", "laddoo khaya",
     (("Vinay", "m"), ("Waheeda", "f"), ("Yogesh", "m"), ("Zara", "f")), 1,
     [("notdid", 0), ("truth", 3), ("notdid", 2), ("did", 2)]),
    ("Exam Register Ka Phata Panna", "Class ke attendance register ka ek panna kisi ne phaad diya.", "panna phaada",
     (("Aditi", "f"), ("Bunty", "m"), ("Charu", "f"), ("Dhairya", "m")), 1,
     [("notdid", 0), ("did", 3), ("liar", 0), ("truth", 0)]),
    ("Bus Ka Gayab Wallet", "Bus me ek yatri ka wallet nikaal liya gaya. Chaar saathi paas hi khade the.", "wallet churaya",
     (("Esha", "f"), ("Farhan", "m"), ("Gauri", "f"), ("Harsh", "m")), 1,
     [("did", 3), ("liar", 3), ("notdid", 2), ("did", 1)]),
    ("Aarti Ka Bujha Diya", "Mandir ki aarti ke beech sabse bada diya kisi ne bujha diya.", "diya bujhaya",
     (("Ishaan", "m"), ("Jaya", "f"), ("Kunal", "m"), ("Lata", "f")), 1,
     [("truth", 1), ("did", 0), ("liar", 1), ("notdid", 3)]),
    ("Corridor Ka Toota Bulb", "Hostel ke corridor ka bulb raat ko toot gaya.", "bulb toda",
     (("Manav", "m"), ("Nandini", "f"), ("Omkar", "m"), ("Payal", "f")), 2,
     [("truth", 1), ("did", 0), ("notdid", 2), ("notdid", 3)]),
    ("Office Ka Gayab Pen", "Manager ka mehenga signature pen meeting ke baad gayab mila.", "pen chhupaya",
     (("Qasim", "m"), ("Ritu", "f"), ("Sahil", "m"), ("Tanvi", "f")), 2,
     [("did", 2), ("truth", 3), ("did", 1), ("notdid", 3)]),
    ("Blackboard Ka Mita Hua Sawaal", "Teacher ka board par likha important sawaal break me kisi ne mita diya.", "sawaal mitaya",
     (("Umesh", "m"), ("Vandana", "f"), ("Wasim", "m"), ("Yamini", "f")), 2,
     [("did", 3), ("truth", 0), ("notdid", 2), ("did", 0)]),
    ("Gaming Room Ka Laptop", "Dosto ke gaming room se ek laptop gayab hua jo ek dost ka tha.", "laptop chhupaya",
     (("Zubin", "m"), ("Aanya", "f"), ("Bilal", "m"), ("Chhavi", "f")), 2,
     [("did", 1), ("did", 3), ("truth", 0), ("did", 2)]),
    ("Valentine Ki Gayab Chocolate", "Fridge ki Valentine wali chocolate raat me kisi ne khaa li.", "chocolate khaya",
     (("Dev", "m"), ("Ekta", "f"), ("Faiz", "m"), ("Geeta", "f")), 2,
     [("truth", 1), ("did", 3), ("did", 0), ("did", 2)]),
    ("Picnic Ka Chhupa Mobile", "Picnic me ek dost ka mobile kisi ne mazaak me chhupa diya.", "mobile chhupaya",
     (("Hemant", "m"), ("Isha", "f"), ("Jatin", "m"), ("Kriti", "f")), 3,
     [("liar", 3), ("did", 2), ("liar", 0), ("truth", 2)]),
    ("Photo Album Ki Phati Tasveer", "Purane album ki ek tasveer kisi ne beech se phaad di.", "photo phaada",
     (("Lakshya", "m"), ("Mitali", "f"), ("Naman", "m"), ("Ojas", "m")), 3,
     [("did", 1), ("did", 3), ("liar", 1), ("notdid", 3)]),
    ("Hostel Ka Kata Hua Cake", "Hostel ke common room me rakha cake raat ko kisi ne aadha khaa liya.", "cake khaya",
     (("Pratik", "m"), ("Roshni", "f"), ("Samar", "m"), ("Tanya", "f")), 3,
     [("liar", 2), ("truth", 2), ("notdid", 2), ("did", 0)]),
    ("Darwaze Par Chipka Sticker", "School ke principal ke darwaze par kisi ne mazakiya sticker chipka diya.", "sticker chipkaya",
     (("Uday", "m"), ("Varsha", "f"), ("Yash", "m"), ("Zoya", "f")), 3,
     [("notdid", 0), ("truth", 2), ("did", 3), ("liar", 2)]),
    ("Cricket Ball Ka Toota Sheesha", "Gali cricket me padosi ki khidki ka sheesha toot gaya.", "sheesha toda",
     (("Abeer", "m"), ("Bhumi", "f"), ("Chirag", "m"), ("Disha", "f")), 1,
     [("truth", 1), ("did", 2), ("did", 1), ("truth", 0)]),
    ("Shaadi Ka Gayab Sehra", "Shaadi se pehle dulhe ka sehra kisi ne chhupa diya.", "sehra chhupaya",
     (("Eklavya", "m"), ("Fiza", "f"), ("Gagan", "m"), ("Hina", "f")), 3,
     [("liar", 1), ("liar", 2), ("did", 3), ("truth", 2)]),
    ("Library Ka Ghisa Hua Pencil", "Library ke study table par rakha khaas pencil kisi ne le liya.", "pencil churaya",
     (("Irfan", "m"), ("Juhi", "f"), ("Kabir", "m"), ("Leena", "f")), 2,
     [("did", 2), ("truth", 2), ("did", 3), ("did", 1)]),
    ("Pandal Ka Band Speaker", "Durga Puja ke pandal ka speaker kisi ne band kar diya.", "speaker band kiya",
     (("Mohit", "m"), ("Neelam", "f"), ("Pranav", "m"), ("Ruchi", "f")), 3,
     [("liar", 3), ("truth", 2), ("did", 3), ("did", 0)]),
    ("Kitchen Ka Khula Dabba", "Maa ke rakhe achar ka dabba kisi ne khol kar khaali kar diya.", "dabba khola",
     (("Sagar", "m"), ("Tina", "f"), ("Urvi", "f"), ("Vedant", "m")), 3,
     [("liar", 2), ("truth", 3), ("did", 0), ("did", 2)]),
    ("Gaadi Ka Kata Hua Tyre Valve", "Society ki parking me ek gaadi ke tyre ka valve kisi ne nikaal diya.", "valve nikaala",
     (("Wriddhi", "f"), ("Xavier", "m"), ("Yuvraj", "m"), ("Zeenat", "f")), 1,
     [("did", 2), ("truth", 2), ("truth", 3), ("liar", 0)]),
    ("Party Ka Gayab Speaker Cable", "College party me DJ ka cable kisi ne kheench liya.", "cable kheencha",
     (("Aryan", "m"), ("Bela", "f"), ("Chetan", "m"), ("Diya", "f")), 1,
     [("liar", 3), ("truth", 3), ("did", 1), ("notdid", 3)]),
    ("Fridge Ka Khaali Doodh", "Raat ko fridge ka saara doodh kisi ne pee liya.", "doodh piya",
     (("Eshan", "m"), ("Falguni", "f"), ("Girish", "m"), ("Hetal", "f")), 1,
     [("truth", 1), ("truth", 2), ("liar", 3), ("did", 0)]),
    ("Group Photo Ka Cropped Face", "Group photo me ek dost ka chehra kisi ne crop kar diya.", "chehra crop kiya",
     (("Ivan", "m"), ("Jiya", "f"), ("Kartik", "m"), ("Lavanya", "f")), 2,
     [("truth", 3), ("did", 3), ("did", 0), ("did", 1)]),
    ("Notice Board Ka Gayab Poster", "College notice board se fest ka poster kisi ne utaar liya.", "poster utaara",
     (("Madhav", "m"), ("Nidhi", "f"), ("Om", "m"), ("Pari", "f")), 2,
     [("did", 2), ("notdid", 1), ("truth", 1), ("notdid", 3)]),
]


def _truth_sets(stmts, culprit):
    """All consistent truth assignments if `culprit` is guilty."""
    out = []
    for t in itertools.product([True, False], repeat=4):
        ok = True
        for i, (kind, j) in enumerate(stmts):
            val = {"did": culprit == j, "notdid": culprit != j, "liar": not t[j], "truth": t[j]}[kind]
            if val != t[i]:
                ok = False
                break
        if ok:
            out.append(t)
    return out


def _say(kind, j, i, names, obj):
    if kind == "did":
        return f"{names[j][0]} ne {obj} hai."
    if kind == "notdid":
        o, v = obj.rsplit(" ", 1)
        return f"Maine {o} nahi {v}."
    who = names[j]
    be = "rahi" if who[1] == "f" else "raha"
    return f"{who[0]} {'jhooth' if kind == 'liar' else 'sach'} bol {be} hai."


def _build(raw):
    title, story, obj, names, rule, stmts = raw
    need = {1: 1, 2: 2, 3: 3}[rule]
    results = {}
    for c in range(4):
        sets = [t for t in _truth_sets(stmts, c) if sum(t) == need]
        results[c] = sets
    culprits = [c for c, s in results.items() if s]
    assert len(culprits) == 1, f"puzzle '{title}' is not uniquely solvable: {culprits}"
    culprit = culprits[0]
    # explanation, one line per hypothesis
    lines = []
    for c in range(4):
        allsets = _truth_sets(stmts, c)
        if not allsets:
            lines.append(f"{names[c][0]} culprit ho to bayan aapas me takraate hain — mumkin nahi.")
        else:
            counts = sorted({sum(t) for t in allsets})
            txt = " ya ".join(str(n) for n in counts)
            ok = need in counts
            lines.append(f"{names[c][0]} culprit ho to {txt} bayan sach nikalte hain — {'niyam se bilkul match!' if ok else 'niyam ke khilaaf.'}")
    solution = " ".join(lines) + f" Isliye culprit {names[culprit][0]} hai."
    suspects = [(names[i][0], f"dost {i + 1}", _say(k, j, i, names, obj)) for i, (k, j) in enumerate(stmts)]
    wrong = [c for c in range(4) if c != culprit]
    clues = [
        RULES[rule],
        "Ye kaam in chaar me se hi kisi ne kiya hai — koi bahar wala nahi.",
        "Har suspect ko ek-ek karke culprit maano aur dekho ki kitne bayan sach nikalte hain.",
        lines[wrong[0]] + " " + lines[wrong[1]],
        lines[wrong[2]],
    ]
    return {"title": title, "level": "hard", "story": story + " Sabne ek-ek bayan diya.", "suspects": suspects,
            "clues": clues, "culprit": culprit, "solution": solution}


CASES_LOGIC = [_build(r) for r in RAW]
