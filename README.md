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

Hold Caps Lock, say a squadmate's name or give an order, then let go. You do not need to aim at anyone: the crosshair is not used to pick who you talk to. The screen shows "Listening..." while you hold the key, and it goes away when you let go.

You do not have to repeat the name every sentence. For one minute after someone answers you, plain questions go to the same person (or to the whole squad, if you talked to the team). For example, after "Miller, what do you see?", you can just say "and what about the enemy?". Saying a new name switches to that person. Orders still go to the squad unless you name someone.

If you say no name, no order, and nobody has answered you in the last minute, the screen shows "Unrecognized." for a few seconds.

A squadmate who carries out an order says nothing, so the order just happens. If an order cannot be done, the screen shows why for a few seconds. Talk replies still appear in chat under the squadmate's name.

- Start speaking within 3 seconds of pressing. If you say nothing in that time, the press resets: the screen shows "Didn't catch that. Press and speak again." Let go and press again.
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
| Pace and mood | slow down, full speed, relax, stay alert, go stealth, combat ready, combat mode |
| Weapons | switch weapons (rifle and launcher, said again switches back), switch to pistol, switch to rifle, switch to launcher |
| Equipment | lasers on, lasers off, flashlights on, flashlights off, silencers on, silencers off, put away |
| Team colours | "Miller, assign red" (one squadmate), "everyone blue" (whole squad), "unassign" (named or everyone). Colours: white, red, green, blue, yellow |

Team colours are not combat modes. "Hold fire" and "open fire" set how the squad shoots. "Assign red" only sets the squadmate's team colour, and it does not change how they fire. An order with a colour and no name ("assign red") is refused with "Say a squadmate's name, or everyone."

Squadmates start relaxed in AWARE mode with no lasers, flashlights or silencers on their weapons, and they stay quiet (no spoken shouts or call-outs). "Lasers on" or "flashlights on" add them back. "Put away" removes the rail and muzzle attachments and stops the laser from coming back. Lasers and flashlights share the one rail, so "flashlights on" swaps the laser out. "Put away" alone is an order only when you say nothing else.

Almost all the words the companion uses are in one file: `voice.toml`, next to `companion.exe`. That covers what you can say, what the NPC answers back, the rules that shape how the NPC talks, its fixed messages, and how long its replies can be. Open it in Notepad to see the full list. To change a phrase or add one, edit the file, save it, and restart `companion.exe`. Each order has a `[[command]]` block: `phrases` is what you say and `ack` is what the NPC answers. Use lower-case words and write numbers as words ("six", not "6").

Marks
-----

Press T while looking at something to mark it. The squad is told, and a dot appears over it. The T mark is the only thing orders use: the crosshair is not used for anything else.

| Colour | Meaning |
|---|---|
| Blue | Your side |
| Red | Any other side |
| Purple | Civilians |
| Orange | Objects and ground |

Then say "go there", "look at that", "watch that", "suppress that" or "shoot that". With nothing marked, these say "Press T to mark something, then speak." and nobody moves.

Voice marks go on your map. Say the word "mark" for every map mark:
- "mark that" or "mark here" puts a numbered marker on your T mark
- "delete mark two" removes one
- "clear the marks" removes them all

"Who is that" and "put that on my map" never place a marker.

Ask "what is that?" about a marked object, such as a church, rock or tree, and your squadmate names it when the game gives it a name. If not, they say they can't tell.

Looking and watching
--------------------

Say where the squad should watch with their heads:

- Compass: "watch north", "watch north east", "watch southwest" (all eight points)
- Around you: "watch my six" or "watch behind", "watch left", "watch right"
- Where you look: "look where I'm looking"
- Back to normal: "eyes front" or "stop watching"

Say "Miller, watch north" to move one squadmate's head. Without a name, the whole team turns.

The watch stays on until you change it. Orders like "hold fire", "crouch" or "reload" do not stop it. Orders that move the squad ("go there", "follow me", "regroup", "hold position") do. A squadmate who is standing still turns their body too for a big turn.

Troubleshooting
---------------

| Message | Fix |
|---|---|
| companion is not running | Start `companion.exe` and wait for READY. |
| mod DLL did not load | Turn BattlEye off and restart Arma 3. |
| no squadmate alive to talk to | Your squad needs a living squadmate in your group. |
| Press T to mark something, then speak. | Press T on the thing or place first, then give the order. |
| Didn't catch that. | Hold the key the whole time you speak. Check your default microphone in Windows Sound settings. |
| Didn't catch that. Press and speak again. | Nothing was heard within 3 seconds. Press the key, then speak. |
| Say a squadmate's name, or everyone. | A colour order needs a name ("Miller, assign red") or "everyone" ("everyone red"). |
| Microphone problem | Windows Settings > Privacy & security > Microphone > allow desktop apps. |
| API key is not valid | Delete `config.json` next to `companion.exe`, then start it again. |
| Nothing happens | Check `@voicenpc` is ticked in the Launcher Mods tab. |
| Phrase file error when starting | The message names the line, for example `command 'hold_fire': ...`. Fix that entry in `voice.toml` and start again. |

Good to know
------------

- Speech is turned into text on your PC. Only that text and a short report of what the NPC can see are sent to Google Gemini.
- The companion keeps your microphone open while it runs, so Windows may show the mic as in use. Close the companion window to release it.
- Your key is stored in `config.json` next to `companion.exe`. Do not share it.
- Settings such as the talk key, mark key, the talk timers (`speech_wait_s`, `max_hold_s`, `silence_margin_db`) and how long a conversation stays with one person (`focus_timeout_s`, 60) are in `config.json`.
- Singleplayer only.

Developers: see [DEVELOPER-README.md](DEVELOPER-README.md).
