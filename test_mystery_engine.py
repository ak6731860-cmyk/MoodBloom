"""Structure checks for the Mystery Club case files (pure data, no Telegram needed)."""
import case_files as cf


def test_every_case_is_well_formed():
    assert len(cf.CASES) >= 10
    titles = set()
    for c in cf.CASES:
        assert c["level"] in cf.LEVELS
        assert len(c["suspects"]) == 4 and all(len(s) == 3 and all(s) for s in c["suspects"])
        assert len(c["clues"]) == 5 and all(len(x) > 15 for x in c["clues"])
        assert 0 <= c["culprit"] < 4
        assert len(c["story"]) > 60 and len(c["solution"]) > 60
        assert c["title"] not in titles
        titles.add(c["title"])
        culprit_first_name = c["suspects"][c["culprit"]][0].split()[-1]
        assert culprit_first_name in c["solution"], c["title"]


def test_gulab_jamun_logic_has_exactly_one_answer():
    # statements: A: B ate. B: D ate. C: C did not eat. D: B is lying.  Exactly one statement is true.
    winners = []
    for culprit in "ABCD":
        a = culprit == "B"
        b = culprit == "D"
        c = culprit != "C"
        d = not b
        if [a, b, c, d].count(True) == 1:
            winners.append(culprit)
    assert winners == ["C"]
    case = next(x for x in cf.CASES if x["title"] == "Aakhri Gulab Jamun")
    assert case["culprit"] == 2
