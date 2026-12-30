"""What her men at an enemy bring (ai/brain/takings.py), and that the next man is paid by it (ai/brain/strike.py)."""

import math

import pytest
import test_brain_strike as beside

strike = beside.strike
takings, aims = strike.takings, strike.aims
HIS, OTHER = "his", "other"  # two enemies; nothing here asks for the number of their place
FARMER = 13  # source: shc-lexicon units.json, UT_FARMER
SPEARMAN = aims.SPEARMAN
AT, FAR = (50, 50), (90, 90)  # source: made up for these tests, two tiles far from each other


def seen(*looks, out=None, mine=AT, keeps=(HIS, OTHER)):
    """Her book after these looks, 100 ticks apart, each the people who live then."""
    t = takings.Takings()
    for n, people in enumerate(looks):
        t.look(100 * n, {7: HIS} if out is None else out, {7: mine}, people, keeps)
    return t


def test_the_same_time_pays_a_man_back_as_in_her_aims():
    assert takings.PAYS_BACK == aims.PAYS_BACK


def test_who_falls_beside_one_of_hers_is_what_he_took():
    farmer, soldier = {4: (HIS, FARMER, (52, 48))}, {5: (HIS, SPEARMAN, (50, 51))}
    t = seen({**farmer, **soldier}, {})
    assert t.killed == {"workers": 1, "soldiers": 1}
    assert t.books[HIS].took == pytest.approx(takings.FALLS + takings.units.price(SPEARMAN))
    assert t.books[HIS].ticks == 100


@pytest.mark.parametrize(
    "why",
    ["too far", "of another enemy", "lives", "became a soldier", "his lord fell", "nobody there"],
)
def test_who_did_not_fall_to_her_men_is_not_counted(why):
    was = {4: (HIS, FARMER, (50, 53) if why == "too far" else AT)}
    if why == "of another enemy":
        was = {4: (OTHER, FARMER, AT)}
    now = {"lives": {4: (HIS, FARMER, FAR)}, "became a soldier": {4: (HIS, SPEARMAN, AT)}}.get(
        why, {}
    )
    keeps = (OTHER,) if why == "his lord fell" else (HIS, OTHER)
    t = seen(was, now, out={} if why == "nobody there" else None, keeps=keeps)
    assert t.killed == {"workers": 0, "soldiers": 0} and not sum(b.took for b in t.books.values())


def test_a_number_given_out_again_is_another_one():
    t = seen({4: (HIS, FARMER, AT)}, {4: (OTHER, FARMER, AT)})
    assert t.killed["workers"] == 1


def test_the_next_man_is_paid_by_the_reckoning_first_and_then_by_what_they_brought():
    t = takings.Takings()
    assert t.paid(HIS, 0.03) == 0.03
    book = t.book(HIS)
    book.ticks = takings.PAYS_BACK  # as much as the reckoning counts
    book.hoped = 0.03 * book.ticks
    assert t.paid(HIS, 0.03) == pytest.approx(0.015)  # they brought nothing
    t.lost(HIS, 960)
    assert t.paid(HIS, 0.03) < 0  # and fell for it
    t.took(HIS, 960 + 0.05 * takings.PAYS_BACK)
    assert t.paid(HIS, 0.03) == pytest.approx(0.04)
    assert t.paid(OTHER, 0.03) == 0.03
    # what those before him brought as reckoned says nothing about one who would find nobody to strike
    book.took, book.lost = book.hoped, 0
    assert t.paid(HIS, 0.03) == 0.03 and t.paid(HIS, -0.01) == -0.01


def test_what_was_long_ago_fades():
    t = takings.Takings()
    t.look(0, {}, {}, {}, ())
    t.took(HIS, 100)
    t.book(HIS).ticks, t.book(HIS).hoped = 200, 50
    t.look(takings.PAYS_BACK, {}, {}, {}, ())
    book = t.books[HIS]
    assert (book.took, book.ticks, book.hoped) == pytest.approx(
        (100 / math.e, 200 / math.e, 50 / math.e)
    )


def plan(gain, what="houses", chance=0.0):
    more = aims.Aim(HIS, what, 4, gain * 1000, 1000, chance)
    return aims.Plan(None, more, 4, gain, 0, gain)


def test_nobody_more_is_raised_for_houses_where_her_men_fall_for_nothing(monkeypatch):
    strikes = strike.Strikes()
    monkeypatch.setattr(strikes, "_near", lambda _s: [])
    s = {"means": {"open": 1, "jobs": 0.02}, "enemies": [HIS], "keeps": {HIS: AT}, "houses": {}}
    s["defence_kinds"] = {HIS: {SPEARMAN: 5}}
    assert strikes._fights(s, plan(0.4)) > strikes._works(s)
    lord = strikes._fights(s, plan(0.4, "lord", 1.0))
    book = strikes.takings.book(HIS)
    book.ticks, book.lost = 8 * takings.PAYS_BACK, 600
    book.hoped = 0.1 * book.ticks
    assert strikes._fights(s, plan(0.4)) < strikes._works(s)
    assert (
        strikes._fights(s, plan(0.4, "lord", 1.0)) == lord > 0
    )  # a lord has a reckoning of his own


def test_what_was_reckoned_for_those_who_are_at_his_houses_is_held_against_what_they_bring():
    men = beside.ring(4, beside.OUT)
    strikes, s = beside.squad_at_work(men), beside.picture(men)
    strikes.squads[0].aim = strike.aims.Aim(beside.HIS, "houses", 4, 400.0, 1000.0)
    strikes._look(s)
    strikes._look(dict(s, tick=s["tick"] + 100))
    each = (
        0.1 + strike.assassin.COSTS / strike.aims.PAYS_BACK
    )  # his share, and his price that is taken off it (Aims.offers)
    book = strikes.takings.books[beside.HIS]
    assert (book.ticks, book.hoped) == pytest.approx((400, 400 * each))
    strikes.squads[0].aim = strikes.squads[0].aim._replace(what="lord")
    strikes._look(dict(s, tick=s["tick"] + 100))
    assert book.hoped == pytest.approx(400 * each)


def test_who_falls_at_his_houses_is_in_the_book_and_who_falls_in_a_storm_is_not():
    for storm, lost in ((None, 2 * strike.assassin.COSTS), (beside.storming((101,)), 0)):
        men = beside.ring(4, beside.OUT)
        strikes = beside.squad_at_work(men)
        strikes.squads[0].storm = storm
        strikes._look(beside.picture(dict(list(men.items())[:2])))
        book = strikes.takings.books.get(beside.HIS)
        assert (book.lost if book else 0) == lost
