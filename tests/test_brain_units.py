"""SamurAI's table of all units (ai/brain/units.py) from the game's own numbers (ai/catalog/units.json, fight.json)."""

import importlib.util
from pathlib import Path

BRAIN = Path(__file__).resolve().parent.parent / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


units, army = load("units"), load("army")
ARCHER, PIKE, KNIGHT, ENGINEER, TREBUCHET, SLAVE = (
    22,
    25,
    28,
    30,
    40,
    71,
)  # source: ai/catalog/units.json, "name"


def test_a_unit_costs_its_gold_and_its_weapons_at_the_market():
    # shc-lexicon goods.json: five bows 155, five pikes 180, five pieces of metal armour 290, five swords 290
    assert units.price(ARCHER) == 12 + 31 and units.price(PIKE) == 20 + 36 + 58
    assert units.price(KNIGHT) == 40 + 58 + 58 and units.UNITS[KNIGHT].horse
    assert units.price(ARCHER, {17: 100}) == 112  # another market, another price
    assert units.price(TREBUCHET) == 150  # without the engineers who man it


def test_every_kind_the_reckoning_of_a_fight_knows_stands_in_the_table_but_the_lord_and_the_tent():
    table = army.battle.numbers()
    assert set(table["health"]) - set(units.UNITS) == {
        army.LORD,
        50,
    }  # source: fight.json, 50 is a siege tent
    for kind, unit in units.UNITS.items():
        assert unit.health and unit.health == table["health"].get(kind, unit.health)
        assert unit.gold > 0 and unit.raised


def test_her_prices_and_who_fills_a_moat_come_from_that_table():
    assert army.PRICE == {kind: units.price(kind) for kind in army.PRICE}
    assert (
        SLAVE in army.FILLS_MOATS
        and ENGINEER in army.FILLS_MOATS
        and KNIGHT not in army.FILLS_MOATS
    )
    soldier = army.strike.aims.SOLDIER
    assert (
        soldier[KNIGHT] == units.price(KNIGHT)
        and ENGINEER not in soldier
        and TREBUCHET not in soldier
    )
