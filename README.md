# voicenpc

**Talk to your squad in Arma 3 with your voice.**

Think of it like a walkie-talkie: hold the button, talk, let go. Your squadmates answer you, or they carry out your order.

---

## Quick start

1. Run `companion.exe` and wait for **READY**. Keep the window open.
2. In the Arma 3 Launcher, turn **BattlEye off**, then in the mod loader press Load Local Mod and load the **@voicenpc** folder.
3. Start a singleplayer mission.
4. Hold **Caps Lock**, say **"Miller, hold fire"**, then let go.

---

## What you need

- Windows (64-bit), Arma 3, and a microphone.
- A free **Gemini key**. Get one at https://aistudio.google.com/apikey and click **Create API key**.

---

## First-time setup

1. **Run `companion.exe`.** The first time, it asks for your Gemini key. Copy it, right-click in the window to paste, and press Enter.
2. **Wait for the download.** The first run downloads two AI model folders into `RequiredAiModels` next to `companion.exe`. It needs the internet once, about 1.8 GB in total. The window shows each one:

   ```
   AI models:
     Speech to text (Parakeet v2)   Downloading 40%   [...\RequiredAiModels\Parakeet STT]
     Voice (Kokoro)                 Not downloaded   [...\RequiredAiModels\KOKORO TTS]
   ```

   Both must say **Ready** (or the voice says **Off** or **Failed**, which is fine: replies then show as text only). Later starts skip the download.
3. **Wait for READY.** Speech to text must be Ready before the companion says READY. If it says **Failed**, check your internet and start again.
4. **If Windows says "Windows protected your PC":** click **More info**, then **Run anyway**.
5. **Add the mod in Arma 3.** In the Launcher, go to **Mods**, click **Add local mod**, and pick the **@voicenpc** folder. Make sure it is ticked.
6. **Start a mission.** When you see "voicenpc loaded" in chat, you are ready.

Press **H** in the companion window at any time to see the model status again.

**Spoken replies:** your squadmates talk back with their own voice. Turn this off with `"speak_replies": false` in `config.json`. Turn the volume up or down with `tts_volume` (1.0 is normal, up to 2.0).

---

## How to talk

1. **Hold** Caps Lock (the talk key).
2. **Say** a squadmate's name and what you want.
3. **Let go.**

| Rule | What it means |
|---|---|
| Name someone | "Miller, what do you see?" talks to Miller. |
| Use a number | "Unit two, hold position" talks to unit two. |
| Name several | "Jones and Davis, how are you?" – both answer, one after the other. |
| No name | Orders go to the whole squad. |
| Everyone | "Everyone, follow me" or "Team, follow me" talks to the whole squad. |
| Start fast | Start speaking within 3 seconds, or the press resets. |
| Max time | Each press lasts up to 30 seconds. |
| Skip the name | For one minute after someone answers, plain questions go to them. |
| Talk over a reply | Press the talk key again while a squadmate is still thinking or speaking. The old answer is dropped and your new words take over. |

**On screen:** "Listening..." shows while you hold the key. "Unrecognized." means you did not name anyone or give an order.

**Green dots:** after a squadmate answers, small green dots appear over the people, vehicles and other things that squadmate had in their report, so you can see what they know about. They stay until your next talk. When you place a **Shift+T** mark, green dots also show every man and vehicle within 75 metres of the mark, even before you speak.

A squadmate who carries out an order stays quiet. If an order can't be done, the screen tells you why.

---

## All the commands

Say the phrase in the middle column. You don't need the exact words. Name a squadmate first to send an order to one person.

### Fire

| Say | What happens |
|---|---|
| "Hold fire" | Stop shooting. |
| "Open fire" | Shoot at will. |

### Stance and movement

| Say | What happens |
|---|---|
| "Crouch" | Crouch down. |
| "Stand up" | Stand up. |
| "Get down" | Lie prone. |
| "Follow me" | Follow you. |
| "Regroup" | Gather around you. |
| "Hold position" | Stay where they are. |
| "Flank left" / "Flank right" | Move out 50 metres to that side of you. |
| "Flank" | Asks "Left or right?". Say the side next. |
| "Advance" | Move 40 metres forward of you. |
| "Stay back" | Hold 40 metres behind you. |
| "Radio move" (with a Shift+T mark) | Move to the mark and call it out. |
| "Mount up" | Get in the nearest vehicle within 60 metres. |
| "Careless" | Relaxed: weapons held, no alert. |

### Formations (whole squad)

| Say | What happens |
|---|---|
| "Column" | Line up in a column. |
| "Line" | Spread out in a line. |
| "Wedge" | Form a wedge. |
| "Vee" | Form a vee. |
| "Diamond" | Form a diamond. |
| "File" | Walk single file. |
| "Staggered column" | Walk in a staggered column. |
| "Echelon left" | Angle left. |
| "Echelon right" | Angle right. |

### Speed (whole squad)

| Say | What happens |
|---|---|
| "Slow down" | Walking pace. |
| "Normal speed" | Normal pace. |
| "Full speed" | Sprint. |

### Mood (whole squad)

| Say | What happens |
|---|---|
| "Relax" | Relaxed, weapons lowered. |
| "Stay alert" | Alert, weapons ready. |
| "Go stealth" | Quiet, low profile. |
| "Combat mode" | Combat ready. |

### Weapons

| Say | What happens |
|---|---|
| "Switch weapons" | Swap between rifle and launcher. Say it again to switch back. |
| "Switch to rifle" | Use the rifle. |
| "Switch to launcher" | Use the launcher. |
| "Switch to pistol" | Use the pistol. |

"Target that", "lock on", or "designate target" (with a name or unit number, or to the whole squad) locks the squad on to your Shift+T mark without firing. They aim and get ready; "Shoot that" opens fire.

### Equipment

| Say | What happens |
|---|---|
| "Lasers on" / "Lasers off" | Turn laser sights on or off. |
| "Flashlights on" / "Flashlights off" | Turn weapon lights on or off. |
| "Silencers on" / "Silencers off" | Fit or remove silencers. |
| "Put away" | Remove rail and muzzle attachments. |

### Other orders

| Say | What happens |
|---|---|
| "Target that" | Lock on to the marked thing or spot and get ready (does not fire). Needs a Shift+T mark. |
| "Guard here" | Guard the marked spot. Needs a Shift+T mark. |
| "Reload" | Reload. |
| "No retreat" | Hold the line. |
| "Fall back" | Retreat if needed. |
| "Get out" | Leave the vehicle. |
| "Clear the marks" | Remove all voice marks. |

### Team colours

| Say | What happens |
|---|---|
| "Miller, assign red" | Give Miller the red team colour. |
| "Everyone blue" | Give the whole squad blue. |
| "Unassign" | Remove team colours. |

Colours: white, red, green, blue, yellow. Team colours do not change how anyone shoots. "Hold fire" and "open fire" do that.

**Orders to one team colour.** Say the colour after "team" and the order goes only to the squadmates on that colour:

| Say | What happens |
|---|---|
| "Team blue, hold fire" | Only the blue squadmates hold fire. |
| "Team yellow, move" | Yellow squadmates move to your Shift+T mark (press Shift+T first). |
| "Team red, regroup" | Only the red squadmates regroup on you. |
| "Team green, flank left" | Only the green squadmates flank left. |

Formations, speed and behaviour are squad-wide in the game, so "team blue, wedge" puts the whole squad in wedge. "Team blue" with no order assigns every squadmate blue, as before. If no squadmate has that colour, the companion says so on screen.

### Ask questions

| Say | What happens |
|---|---|
| "Miller, what do you see?" | Miller answers from what he can see. |
| "Where are the enemies?" | Direction, distance and grid. |
| "How many enemies are there?" | The real count, not just the ones listed. |
| "Who owns that truck?" | Side, faction, crew and owner of a marked or nearby vehicle. |
| "What's the weather like?" | Time, date, rain, fog, wind, temperature and visibility. |
| "What's the terrain like?" | Surface, slope, water, buildings, places and roads. |
| "What should we do?" | Tactical advice based on the terrain. |
| "Full report" | Everything the squad knows. |

---

## Points and marks

Orders that point at a place (like "go there" or "shoot that") need a **mark** first.

1. **Look** at the thing or place.
2. **Press Shift+T.** A dot appears on it, and the squad knows where you mean.
3. **Say the order**, such as "Go there", "Shoot that", "Target that", or "Watch that".

With nothing marked, these orders do nothing, and the companion says: "Press Shift+T to mark something, then speak."

To clear your mark, look at the same thing (or the same ground spot) and press **Shift+T** again. It works from any distance. You can also stand close to the mark and press **Shift+T**, or say **"Clear the marks"**. Pressing **Shift+T** on something else places a new mark instead.

When you mark something, your squad gets a report of everything within about 75 metres around it. So if you mark one enemy and ten more are gathered around him, they know about those ten too. Ask "What's around that?", "How many enemies are near the mark?", or "What do you see?" and they can answer.

**Voice marks** put a numbered marker on your map. Say the word **mark**:

| Say | What happens |
|---|---|
| "Mark that" | Marks the spot you pointed at with Shift+T. |
| "Mark enemy" | Marks an enemy. |
| "Mark vehicle" | Marks a vehicle. |
| "Mark building" | Marks a building. |
| "Delete mark two" | Removes marker two. |

Ask "What is that?" about a marked object, and your squadmate names it if they can.

---

## Looking and watching

Tell the squad where to watch with their heads.

| Say | What happens |
|---|---|
| "Watch north" | Look north. Also: north east, east, south east, south, south west, west, north west. |
| "Watch my six" | Watch behind you. |
| "Watch left" / "Watch right" | Watch to that side. |
| "Watch that" | Watch the spot you marked with Shift+T. |
| "Look where I'm looking" | Watch where you are looking. |
| "Eyes front" | Stop watching and face forward. |

Add a name to move one squadmate's head: "Miller, watch north". Without a name, the whole squad turns.

The watch stays on until you change it or say "Eyes front". Walking orders like "follow me" or "go there" do not cancel it: a unit that moves keeps looking the same way.

---

## Change the talk key

You can change the talk key at any time. No restart needed.

1. **Click** the companion window.
2. **Press K.**
3. **Press the new key.** Press **Esc** to cancel.

The game picks up the new key within about 10 seconds.

Press **H** in the same window for a quick help list.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Nothing happens when I talk | Check that the companion says READY and that **@voicenpc** is ticked in the Launcher. |
| "Speech to text could not start" | No internet, or a damaged download. Check your connection, then delete the `RequiredAiModels\Parakeet STT` folder and start again. |
| Voice says **Failed** or **Off** | Replies still show as text. Check the connection and start again to retry the download. |
| The mod did not load | Turn **BattlEye off** and restart Arma 3. |
| "Didn't catch that." | Hold the key the whole time you talk. Check your microphone in Windows Sound settings. |
| "Didn't catch that. Press and speak again." | Nothing was heard within 3 seconds. Press the key, then talk. |
| "Press Shift+T to mark something, then speak." | Look at the thing and press Shift+T first. |
| "Say a squadmate's name, or everyone." | Colour orders need a name ("Miller, assign red") or "everyone" ("everyone red"). |
| Microphone problem | Go to Windows Settings > Privacy & security > Microphone, and allow desktop apps. |
| "API key is not valid" | Delete `config.json` next to `companion.exe`, then start the companion again. |
| "The companion is already running" | Use the window that is already open. |
| Phrase file error at start-up | The message names the line. Fix that entry in `voice.toml` and start again. |

---

## Good to know

- **Your voice stays on your PC.** Speech becomes text, and text becomes a spoken voice, on your computer. Only the text you said, and a short report of what the squad can see, is sent to Google Gemini.
- **Fresh memory each mission.** Starting a new mission, restarting the game, or closing and reopening the companion clears what the squad remembers. They only remember the current mission while the companion stays open.
- **Your key is private.** It is saved in `config.json` next to `companion.exe`. Do not share that file.
- **The microphone stays open** while the companion runs, so Windows may show it as in use. Close the companion window to release it.
- **Singleplayer only.**
- **Want different words?** Open `voice.toml` next to `companion.exe` in Notepad. Edit a phrase, save, then restart the companion.

Developers: see [DEVELOPER-README.md](DEVELOPER-README.md).
