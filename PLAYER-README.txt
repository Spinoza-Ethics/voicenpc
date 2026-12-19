VOCAL NPC for Arma 3
Talk to your AI squadmates with your voice. They answer in side chat.

====================================================================
WHAT YOU NEED
====================================================================
- Arma 3 on Windows (64-bit)
- A microphone
- A free Gemini API key from Google (the setup below shows you how)
- An internet connection

====================================================================
INSTALL (once)
====================================================================
1. Unzip this folder anywhere, for example your Desktop.

2. Copy the "@VocalNPC" folder into your Arma 3 folder.
   To find it: Steam > Library > right-click Arma 3 > Manage >
   Browse local files. Paste "@VocalNPC" there.

3. Double-click companion.exe.
   - If Windows says "Windows protected your PC", click
     "More info", then "Run anyway".
   - The first time, it asks for your Gemini API key:
       a. Open https://aistudio.google.com/apikey
       b. Sign in with a Google account and click "Create API key".
       c. Copy the key, right-click in the companion window to paste
          it, then press Enter.
   - It checks the key and saves it. You only do this once.
   - The first start also downloads a speech model (about 150 MB).

====================================================================
PLAY (every time)
====================================================================
1. Double-click companion.exe. Wait until it says READY.
   Leave that window open while you play.

2. Open the Arma 3 Launcher.
   - Mods tab: tick "@VocalNPC".
   - Turn BattlEye OFF (the mod will not work with BattlEye on).
   - Click Play.

3. Start a singleplayer mission or the Editor (press Preview),
   with at least one AI soldier in your group.

4. Hold RIGHT SHIFT, speak, then let go.
   A few seconds later your squadmate answers in side chat.

====================================================================
IF SOMETHING GOES WRONG
====================================================================
Look at the message in game, or in the companion window.

"companion is not running"
    Start companion.exe and wait for READY.

"mod DLL did not load"
    BattlEye is on. Turn it off in the Launcher and restart Arma 3.

"no AI squadmate with a radio in your group"
    Add an AI soldier to your group. Normal soldiers already carry
    a radio.

"Didn't catch that."
    Hold Right Shift the whole time you talk. Check Windows is using
    the right microphone (Settings > System > Sound > Input).

"Microphone problem"
    Plug in your mic. In Windows go to Settings > Privacy & security >
    Microphone and turn on "Let desktop apps access your microphone".

"API key is not valid"
    Close companion.exe, delete config.json next to it, and start
    companion.exe again to enter a new key.

"The companion is already running"
    One is already open. Use that window, or close it and try again.

Nothing happens at all
    Make sure "@VocalNPC" is ticked in the Launcher Mods tab. When the
    mission starts you should see "Vocal NPC loaded" in chat.

====================================================================
GOOD TO KNOW
====================================================================
- Your voice is turned into text on your own PC. Only the text is
  sent to Google Gemini.
- Your API key is stored only in config.json next to companion.exe.
  Do not share that file.
- Singleplayer only for now.
- Settings live in config.json (open it with Notepad). For example
  "gemini_model" picks which Gemini model answers you.
