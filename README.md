voicenpc
========

An Arma 3 mod that lets you speak to your AI squadmates. Hold a key, talk, let go. They answer in chat or carry out the order.

Install
-------

You need Arma 3 (Windows, 64-bit), a microphone, and a free [Gemini API key](https://aistudio.google.com/apikey).

1. Start the companion.
   Run `companion.exe` and follow the prompts. On first run it asks for your Gemini key and downloads a speech model (about 150 MB). Wait for READY and leave the window open.
   If Windows says "Windows protected your PC", click "More info", then "Run anyway".

2. Add the mod.
   In the Arma 3 Launcher, turn BattlEye off, open Mods, choose "Add local mod", and select the `@voicenpc` folder. Make sure it is ticked. Keep the folder where it is.

3. Play.
   Start a singleplayer mission or the Editor. "voicenpc loaded" appears in chat.

Talk
----

Stand within 20 m of an AI soldier and look at them. Hold Caps Lock, speak, then let go.

| Say | Result |
|---|---|
| "Miller, what do you see?" | Talk to a squadmate by name, from any distance |
| "Where are the enemies?" | Direction, distance and grid |
| "How should we take that hill?" | Advice that uses the real terrain |
| "Team, follow me" | Order the whole squad |
| "Unit 2, hold position" | Order one unit |
| "One and three, hold fire" | Order several units |

Orders
------

Short orders run instantly, without the AI.

| Type | Say |
|---|---|
| Combat | hold fire, open fire, hold position, fall back, reload |
| Movement | follow me, regroup, move here, crouch, stand up, get down |
| Formations | column, line, wedge, vee, diamond, echelon left, echelon right |
| Pace and mood | slow down, full speed, relax, stay alert, go stealth, combat ready |

Marks
-----

Press T while looking at something to mark it. The squad is told, and a dot appears over it.

| Colour | Meaning |
|---|---|
| Blue | Your side |
| Red | Any other side |
| Purple | Civilians |
| Orange | Objects and ground |

Then say "go there", "look at that", "watch that", "suppress that" or "shoot that".

Voice marks go on your map:
- "mark that" marks what the squadmate sees
- "mark here" marks where you aim
- "delete mark two" removes one
- "clear the marks" removes them all

Troubleshooting
---------------

| Message | Fix |
|---|---|
| companion is not running | Start `companion.exe` and wait for READY. |
| mod DLL did not load | Turn BattlEye off and restart Arma 3. |
| no one close enough to talk to | Walk within 20 m of the soldier. |
| Didn't catch that. | Hold the key the whole time you speak. Check your default microphone in Windows Sound settings. |
| Microphone problem | Windows Settings > Privacy & security > Microphone > allow desktop apps. |
| API key is not valid | Delete `config.json` next to `companion.exe`, then start it again. |
| Nothing happens | Check `@voicenpc` is ticked in the Launcher Mods tab. |

Good to know
------------

- Speech is turned into text on your PC. Only that text and a short report of what the NPC can see are sent to Google Gemini.
- Your key is stored in `config.json` next to `companion.exe`. Do not share it.
- Settings such as the talk key, mark key and talk range are in `config.json`.
- Singleplayer only.

Developers: see [DEVELOPER-README.md](DEVELOPER-README.md).
