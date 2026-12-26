# voicenpc

**Talk to your squad in Arma 3 with your voice.**

Think of it like a walkie-talkie: hold the button, talk, let go. Your squadmates answer you, or they carry out your order.

---

[![voicenpc.webp](https://i.postimg.cc/9fSXCW5T/voicenpc.webp)](https://postimg.cc/GBFnjnph)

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
2. **Wait for READY.** The first run downloads a speech model (about 150 MB). This only happens once.
3. **If Windows says "Windows protected your PC":** click **More info**, then **Run anyway**.
4. **Add the mod in Arma 3.** In the Launcher, go to **Mods**, click **Add local mod**, and pick the **@voicenpc** folder. Make sure it is ticked.
5. **Start a mission.** When you see "voicenpc loaded" in chat, you are ready.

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

**On screen:** "Listening..." shows while you hold the key. "Unrecognized." means you did not name anyone or give an order.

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
| "Guard here" | Guard the marked spot. Needs a T mark. |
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

### Ask questions

| Say | What happens |
|---|---|
| "Miller, what do you see?" | Miller answers from what he can see. |
| "Where are the enemies?" | Direction, distance and grid. |
| "What should we do?" | Tactical advice based on the terrain. |
| "Full report" | Everything the squad knows. |

---

## Points and marks

Orders that point at a place (like "go there" or "shoot that") need a **mark** first.

1. **Look** at the thing or place.
2. **Press T.** A dot appears on it, and the squad knows where you mean.
3. **Say the order**, such as "Go there", "Shoot that", or "Watch that".

With nothing marked, these orders do nothing, and the companion says: "Press T to mark something, then speak."

**Voice marks** put a numbered marker on your map. Say the word **mark**:

| Say | What happens |
|---|---|
| "Mark that" | Marks the spot you pointed at with T. |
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
| "Watch that" | Watch the spot you marked with T. |
| "Look where I'm looking" | Watch where you are looking. |
| "Eyes front" | Stop watching and face forward. |

Add a name to move one squadmate's head: "Miller, watch north". Without a name, the whole squad turns.

The watch stays on until you change it. Moving orders like "follow me" or "go there" cancel it.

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
| The mod did not load | Turn **BattlEye off** and restart Arma 3. |
| "Didn't catch that." | Hold the key the whole time you talk. Check your microphone in Windows Sound settings. |
| "Didn't catch that. Press and speak again." | Nothing was heard within 3 seconds. Press the key, then talk. |
| "Press T to mark something, then speak." | Look at the thing and press T first. |
| "Say a squadmate's name, or everyone." | Colour orders need a name ("Miller, assign red") or "everyone" ("everyone red"). |
| Microphone problem | Go to Windows Settings > Privacy & security > Microphone, and allow desktop apps. |
| "API key is not valid" | Delete `config.json` next to `companion.exe`, then start the companion again. |
| "The companion is already running" | Use the window that is already open. |
| Phrase file error at start-up | The message names the line. Fix that entry in `voice.toml` and start again. |

---

## Good to know

- **Your voice stays on your PC.** Speech becomes text on your computer. Only that text, and a short report of what the squad can see, is sent to Google Gemini.
- **Your key is private.** It is saved in `config.json` next to `companion.exe`. Do not share that file.
- **The microphone stays open** while the companion runs, so Windows may show it as in use. Close the companion window to release it.
- **Singleplayer only.**
- **Want different words?** Open `voice.toml` next to `companion.exe` in Notepad. Edit a phrase, save, then restart the companion.

Developers: see [DEVELOPER-README.md](DEVELOPER-README.md).
