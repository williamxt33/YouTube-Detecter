# YouTube Detecter

A desktop tool built to stop people from watching **too much** YouTube — without punishing the *useful* kind.

Not all YouTube is wasted time: you might be following an online lesson or a tutorial, or just listening to music. In those cases the AI won't flag the video as entertainment, so it won't close your tab — it just keeps tracking your time. Only **entertainment** watching counts against your limit.

The project has two parts:

- **`detect.py`** — the core that monitors Chrome, classifies what you're watching, counts your time, and enforces the limit.
- **`gui_app.py`** — a dashboard to view your watch time and charts, and to change your settings (behind a password).

---

## How it works

### `detect.py` — the core
The most important file. It handles all data reading and writing through a module I made, **`data_files.py`**, which retrieves and saves data with extra guarding and protection (it auto-creates missing files, recovers from corrupted ones, and writes atomically so a crash can't leave a half-written file).

### `video_classifier.py` — what are you watching?
Analyzes the current video and decides whether it's **entertainment**, **musical**, or **educational**. It uses **BeautifulSoup** to read the video's title and description, then asks a **local AI model in Ollama** (I use **phi3** because it's fast) to make the decision, and sends the result back to `detect.py`.

### `start_watch_timer` — the heart of the logic
A per-second counter that tracks your **total time**, **time per category**, and **relax time** (entertainment time). When relax time hits the limit you set, it **closes all your YouTube tabs** and makes you wait until the break is over. It saves your data to the JSON files every **10 seconds** (counting happens every second in memory; only the disk write is batched).

It also **kills any leftover chromedriver processes** every time the program starts, to avoid duplicates piling up.

### `gui_app.py` — the dashboard
Built with **CustomTkinter** for a clean interface and **matplotlib** for the charts (a pie chart for category breakdown and a line chart for your trend). From here you can set your **watch limit** and **break duration**.

To change settings you need a password — and the password is **emailed to someone else** (see [How the password lock works](#how-the-password-lock-works)).

---

## Requirements

- **Python 3.12**
- **[Ollama](https://ollama.com/)** with the **phi3** model
- **Google Chrome**
- The Python packages in `requirements.txt`

---

## Full setup

### 1. Clone and install dependencies
```bash
git clone <your-repo-url>
cd YouTubeDetecter

python -m venv venv
venv\Scripts\Activate.ps1          # Windows PowerShell

pip install -r requirements.txt
```

### 2. Install Ollama and the phi3 model
1. Download and install Ollama from <https://ollama.com/>.
2. Pull the model and make sure Ollama is running:
   ```bash
   ollama pull phi3
   ollama serve
   ```

### 3. Set up `secrets.json` (for the email password)
The settings lock emails a password through your Gmail, so you need to provide your own Gmail details:

1. Turn on **2-Step Verification** for the Gmail account you want to send from.
2. Create a **Gmail App Password** (Google Account → Security → App passwords) — it's 16 characters.
3. Create a file named `secrets.json` in the project folder yourself, using this structure, and fill in your own Gmail, app password, and recipient:
   ```json
   {
       "gmail_user": "your_sender_gmail@gmail.com",
       "app_password": "your_16_char_app_password",
       "recipient": "the_email_to_send_to@gmail.com"
   }
   ```
   - `gmail_user` — the account that **sends** the email
   - `app_password` — the app password you just created
   - `recipient` — the email the password is **sent to** (e.g. a parent's)

> `secrets.json` is gitignored — never commit it.

### 4. Start Chrome with remote debugging
The monitor **attaches** to an already-running Chrome — it does not launch it. Start Chrome with the debugging port open:
```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
```

**Tip — make it automatic.** Instead of running that command every time, bake the flag into a Chrome shortcut and pin it, so you just open Chrome the way you normally do:

1. Right-click your Chrome shortcut → **Properties**.
2. In the **Target** box, add ` --remote-debugging-port=9222` to the very end (after the closing quote):
   ```
   "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
   ```
3. Click **Apply**, then **pin that shortcut to your taskbar**.

Now every time you open Chrome from that shortcut, debugging is already on — no command needed.

> ⚠️ The flag only applies when Chrome starts **fresh**. If Chrome is already running, clicking the shortcut just opens a new window in the existing process *without* the flag. So fully close Chrome first (check no `chrome.exe` is left in Task Manager) before reopening with the shortcut.

### 5. Run it
With Chrome (step 4) and Ollama (step 2) running:
```bash
python detect.py     # the background monitor — leave it running
python gui_app.py    # the dashboard — open when you want stats or to change settings
```

All the JSON data files are created automatically on first run — you only need to set up `secrets.json` yourself.

---

## How the password lock works

You can't change your own limits. To open the Settings panel, the app emails a one-time password to the `recipient` in `secrets.json`. So you need **someone else's phone** to read it.

Example: a kid who wants to change their limit triggers the email, which goes to their supervisor (e.g. their mom). The mom reads the password and gives it to them to unlock Settings — so the limits can only be changed with the supervisor's approval.

---

## Building executables (optional)

```powershell
pyinstaller detect.spec
pyinstaller gui_app.spec
```
The exes appear in `dist/`. For the email feature to work in the built app, copy your `secrets.json` next to the exe:
```powershell
Copy-Item secrets.json dist\
```
