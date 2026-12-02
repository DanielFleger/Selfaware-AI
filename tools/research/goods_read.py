"""All goods of the game with their names and market prices, base game and Liga, each value with its source - the base of the
marketplace page and of every 'gold' block (Daniel 01.12.2026 23:16: "ja mache direkt alle gebaeude nacheinander").

- names: cr.tex group 2 'Goods types' is in resource-type (RT) order, English install and German install (never translated by us)
- prices: RenderingDefinedData (VA 0x005C2A6C) + 0x54754 DAT_BuyPricePerResource int[26] and + 0x547BC DAT_SalesPricePerResource
  int[25] (lore_spec.json 'gold', read 01.12.2026; wood = RT 2: buy 20, sell 5)
- Liga: liga_ai.json resources[<key>].buy / .sell; which key belongs to which RT is paired by name in data/research/shc_wiki/goods_liga.json

Call: python tools/research/goods_read.py <game.exe> <liga_ai.json> -> data/research/shc_wiki/goods.json
"""

import io
import json
import os
import struct
import sys

IMAGE_BASE = 0x400000  # source: PE header of Stronghold Crusader.exe (file offset = VA - image base for .data)
RDD_VA = 0x005C2A6C  # source: lore_spec.json gold.rendering_data_va (checked 01.12.2026: MalePeasantSFXNames at +0xC reads 'Null.wav')
BUY_OFF = 0x54754  # source: lore_spec.json gold.buy_table (DAT_BuyPricePerResource int[26])
SELL_OFF = 0x547BC  # source: lore_spec.json gold.sell_table (DAT_SalesPricePerResource int[25])
BUY_N = 26  # source: same declaration int[26]
SELL_N = 25  # source: same declaration int[25]


def main(exe_path, liga_path):
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    from wiki_nav import cr_tex

    d = os.path.join("data", "research", "shc_wiki")
    t = json.load(io.open(os.path.join(d, "texts.json"), encoding="utf-8"))
    en = cr_tex(t["en"], t["text_start_byte"])(2)
    de = cr_tex(t["de"], t["text_start_byte"])(2)
    exe = open(exe_path, "rb").read()
    rdd = RDD_VA - IMAGE_BASE
    buy = struct.unpack_from("<%di" % BUY_N, exe, rdd + BUY_OFF)
    sell = struct.unpack_from("<%di" % SELL_N, exe, rdd + SELL_OFF)
    liga = json.load(io.open(liga_path, encoding="utf-8"))["resources"]
    pairs = json.load(io.open(os.path.join(d, "goods_liga.json"), encoding="utf-8"))[
        "rt_to_liga_key"
    ]
    limits = None
    for line in io.open(
        os.path.join("data", "research", "worker_states", "data_dump.txt"), encoding="utf-8"
    ):
        if "DAT_StorageLimitResourceTypeArray" in line:
            limits = [int(v) for v in line.split(" : ")[1].split()]
    if limits is None:
        raise SystemExit("DAT_StorageLimitResourceTypeArray not in data_dump.txt")
    goods = []
    for rt in range(1, min(len(en), BUY_N)):
        if not en[rt]:
            continue
        key = pairs.get(str(rt))
        lg = liga.get(key, {}) if key else {}
        goods.append(
            {
                "rt": rt,
                "name_en": en[rt],
                "name_de": de[rt] if rt < len(de) else "",
                "buy_game": buy[rt],
                "sell_game": sell[rt] if rt < SELL_N else None,
                "liga_key": key,
                "buy_liga": lg.get("buy"),
                "sell_liga": lg.get("sell"),
                "storage_limit": limits[rt],
            }
        )
    out = {
        "_source": "tools/research/goods_read.py: names cr.tex group 2 (RT order, English and German install); prices "
        "RenderingDefinedData+0x54754 buy int[26] / +0x547BC sell int[25] in %s; Liga liga_ai.json resources (key per RT: "
        "goods_liga.json). storage_limit = how many of a good one storage place holds (DAT_BuildingDefinedData."
        "DAT_StorageLimitResourceTypeArray, data_dump.txt:16; buildingHasSpaceForResource 0x0040BE70 - one good per place). "
        "A Liga value 'null' = the Liga file sets none, the game value stays. A price is the price of 5 pieces: a market buy "
        "gives 5 pieces for it and a sale pays price / 5 per piece (ProcessBuyOrSell 0x00465E60, funktionswissen spiel_159.txt:484-525; "
        "importTradingCosts 0x004B7800 copies these exe tables into the game's price table, spiel_091.txt:1-37). That the Liga "
        "values fill the same table was not checked." % os.path.basename(exe_path),
        "goods": goods,
    }
    io.open(os.path.join(d, "goods.json"), "w", encoding="utf-8").write(
        json.dumps(out, ensure_ascii=False, indent=1)
    )
    print("goods", len(goods), [(g["name_en"], g["buy_game"], g["sell_game"]) for g in goods[:4]])


if __name__ == "__main__":
    main(*sys.argv[1:])
