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

- Start speaking within 3 seconds of pressing. If you say nothing in that time, the press resets: chat shows "Didn't catch that. Press and speak again." Let go and press again.
- Once you have started speaking, you can keep talking for up to 30 seconds. At 30 seconds your words are sent for an answer, as if you had let go.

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
| Weapons | switch weapons (rifle and launcher, said again switches back), switch to pistol, switch to rifle, switch to launcher |
| Equipment | lasers on, lasers off, flashlights on, flashlights off, silencers on, silencers off, put away |

Squadmates start with an IR laser on their rail. "Put away" removes the rail and muzzle attachments and stops the laser from coming back. Lasers and flashlights share the one rail, so "flashlights on" swaps the laser out. "Put away" alone is an order only when you say nothing else.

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

Looking and watching
--------------------

Say where the squad should watch with their heads:

- Compass: "watch north", "watch north east", "watch southwest" (all eight points)
- Around you: "watch my six" or "watch behind", "watch left", "watch right"
- Where you look: "look where I'm looking"
- Back to normal: "eyes front" or "stop watching"

Say "Miller, watch north" to move one squadmate's head. Without a name, the whole team turns.

Troubleshooting
---------------

| Message | Fix |
|---|---|
| companion is not running | Start `companion.exe` and wait for READY. |
| mod DLL did not load | Turn BattlEye off and restart Arma 3. |
| no one close enough to talk to | Walk within 20 m of the soldier. |
| Didn't catch that. | Hold the key the whole time you speak. Check your default microphone in Windows Sound settings. |
| Didn't catch that. Press and speak again. | Nothing was heard within 3 seconds. Press the key, then speak. |
| Microphone problem | Windows Settings > Privacy & security > Microphone > allow desktop apps. |
| API key is not valid | Delete `config.json` next to `companion.exe`, then start it again. |
| Nothing happens | Check `@voicenpc` is ticked in the Launcher Mods tab. |

Good to know
------------

- Speech is turned into text on your PC. Only that text and a short report of what the NPC can see are sent to Google Gemini.
- The companion keeps your microphone open while it runs, so Windows may show the mic as in use. Close the companion window to release it.
- Your key is stored in `config.json` next to `companion.exe`. Do not share it.
- Settings such as the talk key, mark key, talk range and the talk timers (`speech_wait_s`, `max_hold_s`, `silence_margin_db`) are in `config.json`.
- Singleplayer only.

Developers: see [DEVELOPER-README.md](DEVELOPER-README.md).
