# 🎵 Anghami Discord RPC

Show your currently playing **Anghami** song as a Discord activity status so your friends can see what you're listening to!

![Discord Preview](https://i.imgur.com/placeholder.png)

---

## 🚀 Quick Start

### 1. Create a Discord Application

1. Go to the **[Discord Developer Portal](https://discord.com/developers/applications)**
2. Click **"New Application"**
3. Name it something like **"Anghami"** (this name shows as the app name on Discord)
4. Copy the **Application ID** — you'll need it on first launch

#### (Optional) Add Album Art

1. In your application, go to **Rich Presence → Art Assets**
2. Upload an Anghami logo image
3. Name the asset exactly: `anghami_logo`
4. This will show as the large icon in your Discord status

### 2. Install Dependencies

```bash
cd "e:\antigravity projects\discord apperance"
pip install -r requirements.txt
```

### 3. Run

```bash
python main.py
```

On first launch, it will prompt you for the Discord Application ID. This is saved and you won't need to enter it again.

---

## 💻 Usage

### Normal Mode (System Tray)
```bash
python main.py
```
Runs as a system tray app. Right-click the purple icon for controls.

### Console Mode
```bash
python main.py --console
```
Runs without the tray icon — useful for debugging.

### Debug Mode
```bash
python main.py --debug
```
Lists all active media sessions on your system. Use this to verify Anghami is detected.

---

## 🔧 Configuration

Settings are stored in `%APPDATA%\AnghamiDiscordRPC\settings.json`:

| Setting | Default | Description |
|---------|---------|-------------|
| `discord_client_id` | `""` | Your Discord Application ID |
| `poll_interval` | `5` | Seconds between media checks |
| `update_interval` | `15` | Minimum seconds between Discord updates |
| `anghami_keywords` | `["anghami"]` | Keywords to match Anghami's media session ID |
| `large_image_key` | `"anghami_logo"` | Discord art asset name |
| `show_album` | `true` | Show album name in presence |

---

## 🐛 Troubleshooting

### "No active media sessions found"
- Make sure Anghami is **actually playing** a song (not just open)
- Try running `python main.py --debug` to see what sessions Windows detects

### "Could not connect to Discord"
- Make sure **Discord is open** on your PC
- Check that **"Display current activity"** is enabled in Discord Settings → Activity Privacy

### Anghami isn't detected but other players are
- Run `python main.py --debug` and look for Anghami's source ID
- Add that exact ID to the `anghami_keywords` list in your settings file

### Status doesn't appear for friends
- Other users need to click your profile to see Rich Presence
- It may take up to 15 seconds for updates to propagate

---

## 📁 Project Structure

```
├── main.py              # Entry point
├── anghami_rpc.py       # Core polling loop
├── media_session.py     # Windows Media Session API wrapper
├── discord_presence.py  # Discord Rich Presence wrapper  
├── tray_app.py          # System tray application
├── config.py            # Configuration management
└── requirements.txt     # Python dependencies
```

---

## 📝 License

MIT — Do whatever you want with it! 🎶
