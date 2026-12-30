# Play against SamurAI

SamurAI is a computer player for Stronghold Crusader 1.41 that runs beside the game as a Python program.

You need: Windows, Python 3.11 or newer (with the `py` launcher), Stronghold Crusader 1.41 and UCP 3.0.7.

1. Make a copy of your game folder and install UCP into it with the UCP3-GUI. The settings of UCP in that copy get replaced
   (the old ones are kept beside them).
2. In the store of the GUI get these extensions, in these versions: winProcHandler 1.0.0, graphicsApiReplacer 1.3.0,
   gmResourceModifier 0.2.0, textResourceModifier 0.3.0, aicloader 1.1.2, files 1.3.0, aivloader 1.0.0, aiSwapper 1.3.0.
3. Unpack this package anywhere, double-click `Install.cmd` and choose the copied game folder. If something is missing it
   says what, and changes nothing.
4. Double-click `Play.cmd`. It starts the game. Do not start the game by hand: it has to run with `--ucp-no-security`,
   because the bridge to SamurAI is not a signed extension.
5. Start a custom skirmish and choose SamurAI. She sits in the Abbot's place, the last head in the list. Several of
   her in one match work, too.

Leave the black window open while you play: SamurAI is in there. She writes in it what she does and why - in German so far.

What she knows that you do not: where every unit and building on the map stands (only assassins are hidden from her as they are
from you), and where the next shots will land, because she reads the game's random numbers. She gets no gold, goods or troops
beyond the rules, and she does not read your stocks. Her program lists all her rules in the file `fairness.json`.

She cannot fill in moats yet: against a castle with water all around, her assassins find no way in.

The game opens in a window of 1920 x 1080 at the top right of the screen. Change that in the UCP3-GUI under "Graphics API
Replacer", but leave "continue out of focus" on "render": otherwise the game stops when you click on another window.

Only single player. Every match is recorded in `Selfaware-AI/data/research/matches`, on your PC only
(1 to 14 MB each so far). If something goes wrong, `ucp3.log` in the game folder and the folder `logs` beside `Play.cmd` help most.
