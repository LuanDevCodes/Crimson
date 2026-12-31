<h1 align="center">
  <img src="crimson/Icons/Crimson.png" width="40" valign="middle"> 
  Project Crimson - Cross-Platform Media Archiving Client
</h1>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv3-blue" alt="License: GPLv3"></a>
  <img src="https://img.shields.io/badge/Release-v5.0.0-brightgreen" alt="Release: v5.0.0">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/GUI-PySide6%20(Qt6)-41CD52?logo=qt&logoColor=white" alt="PySide6 Qt6">
  <img src="https://img.shields.io/badge/Engine-yt--dlp%20%7C%20FFmpeg-E50914" alt="Engine: yt-dlp & FFmpeg">
  <img src="https://img.shields.io/badge/Platforms-Windows%20%7C%20Linux-8A63D2" alt="Platforms">
</p>

<p align="center">
  <sub>English &nbsp;|&nbsp; <a href="README_Translates/README_portuguese.md">Português (Brasil)</a></sub>
</p>

## = Project Description
Crimson is a cross-platform desktop application developed in Python with modern graphical rendering (PySide6 / Qt6), engineered to simplify and automate local media archiving and audio/video stream extraction across multiple desktop environments. The project brings together the extraction engine of `yt-dlp` and the multimedia processing pipeline of `FFmpeg` behind an elegant, responsive, and hardware-efficient graphical interface with native vector anti-aliasing on both Windows and Linux. 

The software autonomously manages its underlying extraction engine, performing automated integrity checks and updates to maintain compatibility with modern streaming protocols and format standards. Created as an open-source educational utility, Crimson provides the community with a safe, accessible, and lightweight desktop alternative for offline media backup and educational content preservation.

## ❏ Graphical Interface & Themes

### → Release 5.0.0 (Current)
<div align="center">
  <p><b>Main Window Overview (Frutiger Aero Theme - PySide6)</b></p>
  <img src="Screenshots/Crimson_main_window.png" alt="Crimson Main Window" width="85%">
  
  <br><br>
  
  <p><b>Real-Time Asynchronous Download & Transfer Progress</b></p>
  <img src="Screenshots/Crimson_download_starting.png" alt="Starting Download" width="45%">
  &nbsp;
  <img src="Screenshots/Crimson_download_progress.png" alt="Download Progress" width="45%">

  <br><br>

  <p><b>Settings Panels: System, Advanced & About</b></p>
  <img src="Screenshots/Crimson_settings_tab.png" alt="System Tab" width="30%">
  &nbsp;
  <img src="Screenshots/Crimson_advanced_tab.png" alt="Advanced Tab" width="30%">
  &nbsp;
  <img src="Screenshots/Crimson_about_tab.png" alt="About & Repositories Tab" width="30%">

  <br><br>

  <p><b>Sequential Archiving & Supported Platforms</b></p>
  <img src="Screenshots/Crimson_sequential_archiving.png" alt="Sequential Archiving Queue" width="45%">
  &nbsp;
  <img src="Screenshots/Crimson_supported_platforms.png" alt="Supported Platforms Dialog" width="45%">
</div>

<br>

## Δ Libraries & Core Technologies
- **Python 3.x**
- **yt-dlp**: Core extraction engine handling raw multimedia streams.
- **PySide6 (Qt6)**: Graphical user interface powered by Qt 6 with native anti-aliasing, uniform cross-platform styling (Fusion), modular action cards, and dynamic theme rendering.
- **Threading**: Asynchronous task scheduling ensuring a zero-freeze experience, decoupling heavy download pipelines from the graphical event loop.
- **json & os & platform**: Native system persistence adapting user configuration paths per platform (`%LOCALAPPDATA%` on Windows, XDG on Linux).
- **urllib.request & zipfile**: Modular updater that fetches the latest official `yt-dlp` release (only when a newer one exists) with streaming chunking and network protection timeouts, applied on the next app launch.
- **re**: Precompiled regex cleaning for progress parsing.
- **webbrowser**: Standard redirection module for repository and credits navigation.
- **Deno**: JavaScript runtime recommended by `yt-dlp`, bundled with the Windows and Linux executables and used when a page requires JavaScript.

## § Features
- **Many formats**: Audio in `mp3`, `m4a`, `aac`, `opus`, `ogg`, `flac`, `alac`, `wav` and `aiff`. Video in `mp4`, `mkv`, `webm`, `mov` and `gif` (first 15 seconds).
- **Your choice of quality**: From 48 to 320 kbps for audio and from 144p to 4320p for video. If a video size is not available, Crimson delivers the closest one and tells you.
- **Playlists and queue**: Download whole playlists or queue up to 50 links with Sequential Archiving.
- **Pause and resume**: If the connection drops during a single download, or the disk fills up, it is paused, not lost.
- **Fast videos**: FFmpeg joins image and sound in seconds, without re-encoding, so the original quality is kept.
- **Default folder**: Choose once where to save, and files go straight there, named after the media title.
- **12 themes**: From Frutiger Aero to animated themes made with real images and artwork. Animations can be turned off.
- **Errors you can understand**: A short explanation in your language instead of technical messages.
- **Always up-to-date engine**: `yt-dlp` updates itself in the background, and every file is verified before use (on Flatpak, updates come from Flathub).
- **Lightweight**: The window stays responsive during downloads, and animations stop when it is minimized.

## ಄ Supported Languages (63 Native Languages)

All 63 languages are fully translated, and the in-app menu shows each one by its native name (some languages are hidden if your system has no font for them). Arabic, Persian and Urdu use a right-to-left layout.

<table>
  <tr><td>አማርኛ (Amharic)</td><td>&lrm;العربية (Arabic)</td><td>Azərbaycanca (Azerbaijani)</td><td>Bamanankan (Bambara)</td></tr>
  <tr><td>বাংলা (Bengali)</td><td>Български (Bulgarian)</td><td>Català (Catalan)</td><td>中文 (Simplified Mandarin)</td></tr>
  <tr><td>Hrvatski (Croatian)</td><td>Čeština (Czech)</td><td>Dansk (Danish)</td><td>Nederlands (Dutch)</td></tr>
  <tr><td>English</td><td>Eesti (Estonian)</td><td>Filipino / Tagalog</td><td>Suomi (Finnish)</td></tr>
  <tr><td>Français (French)</td><td>Deutsch (German)</td><td>Ελληνικά (Greek)</td><td>ગુજરાતી (Gujarati)</td></tr>
  <tr><td>Kreyòl ayisyen (Haitian Creole)</td><td>Harshen Hausa (Hausa)</td><td>हिन्दी (Hindi)</td><td>Magyar (Hungarian)</td></tr>
  <tr><td>Igbo</td><td>Bahasa Indonesia</td><td>Italiano (Italian)</td><td>日本語 (Japanese)</td></tr>
  <tr><td>ಕನ್ನಡ (Kannada)</td><td>Қазақша (Kazakh)</td><td>ខ្មែរ (Khmer)</td><td>한국어 (Korean)</td></tr>
  <tr><td>Latina (Latin)</td><td>Latviešu (Latvian)</td><td>Lietuvių (Lithuanian)</td><td>Bahasa Melayu (Malay)</td></tr>
  <tr><td>മലയാളം (Malayalam)</td><td>मराठी (Marathi)</td><td>नेपाली (Nepali)</td><td>Norsk (Norwegian)</td></tr>
  <tr><td>&lrm;فارسی (Persian)</td><td>Polski (Polish)</td><td>Português (Brasil)</td><td>ਪੰਜਾਬੀ (Punjabi)</td></tr>
  <tr><td>Runasimi (Quechua)</td><td>Română (Romanian)</td><td>Русский (Russian)</td><td>Српски (Serbian)</td></tr>
  <tr><td>Slovenčina (Slovak)</td><td>Español</td><td>Kiswahili (Swahili)</td><td>Svenska (Swedish)</td></tr>
  <tr><td>தமிழ் (Tamil)</td><td>తెలుగు (Telugu)</td><td>ไทย (Thai)</td><td>繁體中文 (Traditional Chinese)</td></tr>
  <tr><td>Türkçe (Turkish)</td><td>Українська (Ukrainian)</td><td>&lrm;اردو (Urdu)</td><td>Oʻzbekcha (Uzbek)</td></tr>
  <tr><td>Tiếng Việt (Vietnamese)</td><td>Yorùbá (Yoruba)</td><td>isiZulu (Zulu)</td></tr>
</table>

Translation reviews by native speakers are very welcome: if you find a term that sounds unnatural in your language, please open an issue.

Language selection takes effect immediately from the Settings Panel without restarting the application.

## ദ്ദി( • ᴗ - ) ✧ Supported Operating Systems

Crimson automatically detects the host operating system (`platform.system()`) and configures system paths, FFmpeg discovery, and command executors accordingly.

### Windows
| Edition | Status |
|---|---|
| Windows 10 / 11 (x64) | [✓] Full Support |

### Linux
> [!NOTE]
> The recommended way to install Crimson on Linux is through **[Flathub](https://flathub.org/apps/io.github.luandevcodes.Crimson)**, which works on any distribution and brings every dependency. The standalone executable (`.tar.gz`) works best on recent distributions.
>
> To run from source, `ffmpeg` should be installed through your distribution package manager. PySide6 and remaining dependencies are installed in the Python virtual environment. See the [Linux Guide](Guides/Guide_Linux.md) for full instructions.

| Family | Example Distributions | Status |
|---|---|---|
| **Arch Linux** | CachyOS, Manjaro, EndeavourOS, Arch | [✓] Full Support |
| **Debian / Ubuntu** | Ubuntu, Linux Mint, Pop!_OS, Zorin OS | [✓] Full Support |
| **Fedora / RHEL** | Fedora, AlmaLinux, Rocky Linux | [✓] Full Support |
| **openSUSE** | Tumbleweed, Leap | [✓] Full Support |
| **Alpine Linux** | Alpine Linux | [✓] Full Support |

## + Usage Guide & Environment Setup

### Windows
1. **Dependencies**: Install required packages using `pip install -r Requirements/requirements_windows.txt`.
2. **Local FFmpeg**: Create an `ffmpeg` folder in the project root containing `ffmpeg.exe` and `ffprobe.exe`:
**[ » Access FFmpeg Builds Repository ](https://github.com/BtbN/FFmpeg-Builds/releases)**
3. The application automatically appends the local `ffmpeg` folder to the runtime `os.environ["PATH"]`.
4. **Local Deno**: Create a `deno` folder in the project root containing `deno.exe`, extracted from `deno-x86_64-pc-windows-msvc.zip`:
**[ » Access Deno Releases ](https://github.com/denoland/deno/releases)**
5. **Compile**: Run `Compile_project\Windows.bat` to generate the standalone portable executable inside `dist/`, plus the release package `dist/Crimson-windows-x64.zip` (executable, license files and FFmpeg version info).

### Linux
1. **System FFmpeg**: Install FFmpeg via your package manager (e.g., `sudo pacman -S ffmpeg` or `sudo apt install ffmpeg`).
2. **Virtual Environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -r Requirements/requirements_linux.txt
   python -m crimson
   ```
3. **Compile**: Place the `deno` file (from `deno-x86_64-unknown-linux-gnu.zip`, [Deno Releases](https://github.com/denoland/deno/releases)) in a `deno` folder in the project root, then run `bash Compile_project/Linux.sh` to produce the standalone binary `dist/Crimson`, plus the release package `dist/Crimson-linux-x86_64.tar.gz` (binary and license files).
4. **Install (optional)**: `pip install .` creates the `crimson` command, or use the Meson build system (`meson setup build --prefix=/usr && meson install -C build`) to also install the desktop entry, AppStream metadata and icons.
5. Consult the full **[Linux Guide](Guides/Guide_Linux.md)** for desktop launcher integration (`.desktop`).

## ° Advanced Optimization & Core Technologies
Crimson features core optimizations designed to resolve common bottlenecks such as network instability, high CPU usage, and outdated static libraries:
- **Adaptive Stream Compatibility**: Using updated extractor profiles, Crimson selects optimal high-definition audio and video streams (1080p and 4K) compatible with native FFmpeg multiplexing.
- **Reduced CPU & GPU Usage**: Powered by PySide6 (Qt6) with native Fusion rendering, RAM icon caching, progress bar throttling, and automatic animation pausing when minimized, saving ~85% of graphical CPU cycles.
- **Modular Download Engine Injection**: Crimson fetches the latest `yt-dlp` package from PyPI (checked at most once a day), validates its SHA-256 and structure in a staging directory, and dynamically injects it into Python's runtime module search path (`sys.path.insert`).

## • Build Architecture (Cross-Platform Releases)
Crimson is structured for clean packaging via **PyInstaller** into standalone release artifacts. On Windows, it generates a portable `.exe` packed in a `.zip`; on Linux, an ELF binary bundled within a `.tar.gz` archive preserving executable permissions. Both packages include `LICENSE`, `THIRD_PARTY_NOTICES.md` and the `licenses/` folder required by the bundled libraries. Build automation scripts are located in `Compile_project/` (`Linux.sh` and `Windows.bat`).

## ▪ Project Structure
Since V.4.0.0, Crimson is a modular Python package (`crimson/`) with its own build system (**Meson**, see `meson.build`, plus `pyproject.toml` for `pip`):

| Module | Responsibility |
|---|---|
| `crimson/main.py` | Application startup |
| `crimson/janela.py` | Main window and download flow |
| `crimson/dialogos.py` | Settings/About and Supported Platforms dialogs |
| `crimson/widgets.py` | Custom widgets (dropdown, progress bar, switch, animated background) |
| `crimson/motor.py` | yt-dlp and FFmpeg download engine, pause mechanism and process cleanup |
| `crimson/idiomas.py` / `crimson/temas.py` | The 63 translations and the 12 visual themes |
| `crimson/config.py` / `crimson/estado.py` | Saved settings, paths and shared state |
| `crimson/icones.py` | Icon loading and theme recoloring |
| `data/` | Desktop entry and AppStream metadata for Linux |

The legacy single-file version (V.3.0.1) is kept in `Crimson_Old/` for reference only.

---

## ◉ Credits & Repositories
This project was created with the assistance of artificial intelligence (AI) tools, seeking continuous improvement and learning while transparently acknowledging their role in code structuring and support.
Furthermore, it was only made possible thanks to the *Open Source* communities and the developers and artists who freely provide vital tools. My deepest thanks to:

### ◓ Core Technologies
- **[yt-dlp](https://github.com/yt-dlp/yt-dlp)**: Primary media extraction engine.
- **[FFmpeg Builds](https://github.com/BtbN/FFmpeg-Builds/releases)**: Integrated media processor and converter.

### ◒ Design & Icons
- **[Material Symbols](https://github.com/google/material-design-icons)** (Google, Apache License 2.0): interface icons (question mark, trash, play, pause, settings, community, cleaning, folder, refresh and text).
- **[GitHub logo](https://brand.github.com/)**: official logo, used only to link to GitHub repositories. It is a trademark of GitHub, Inc.
- **Crimson icon**: created by LuanDevCodes.

---

## ! Legal Disclaimer

- **No Affiliation**: Project Crimson is an independent personal open-source tool and is not affiliated with, endorsed by, or in any way associated with any media hosting service or platform.
- **Trademarks**: All product names, logos, trademarks, and registered trademarks mentioned or referenced in this project belong to their respective owners.
- **Fair Use & User Responsibility**: Crimson is provided as a general-purpose offline media archiving and format conversion client. Users are solely responsible for ensuring that their downloads comply with applicable local copyright laws, intellectual property rights, and the terms of service of each content provider.

---

## ◈ License

Project **Crimson** is licensed under the **[GNU General Public License v3.0 (GPLv3)](LICENSE)**.

This software is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the [LICENSE](LICENSE) file for more details.

For third-party dependencies, licenses, and icon attributions, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

**Developed by LuanDevCodes** <br>
*Ad Infinitum*