---
tags: [grevikt, tools]
---

# Exfil Viewer

`grevikt-exfil-viewer.html` — standalone HTML file, no server required.

---

## What It Is

A self-contained browser application for reviewing exfil ZIP archives offline. Operators export a ZIP from the C2 (`POST /api/exfil/archive`), download it, then open this viewer to browse the contents locally.

No server, no authentication, no network — runs entirely in the browser.

---

## How to Use

1. Go to OpsPage → EXFIL tab in the C2
2. Select sessions → Export ZIP archive
3. Download the archive
4. Open `grevikt-exfil-viewer.html` in any modern browser
5. Drop the ZIP file onto the viewer (or click to select)

---

## ZIP Structure Expected

```
archive.zip
├── {ip}_{hostname}_{user}/
│   ├── screenshots/
│   │   ├── screenshot_2024-01-01T12.00.00.png
│   │   └── ...
│   ├── keylog/
│   │   └── keylog_2024-01-01.txt
│   ├── credentials/
│   │   └── creds_chrome.json
│   ├── files/
│   │   └── Documents_report.docx
│   └── audio/
│       └── audio_mic_60s.wav
├── 192.168.1.5_DESKTOP-ABC_john/
│   └── ...
```

---

## Features

### Navigation

- Three-level sidebar: **Session → Category → File**
- Session display: strips IP prefix, shows `hostname_user` only
- Category detection: from ZIP subfolder name (e.g., `screenshots/` → "Screenshots")
- Session overview panel: category cards showing file counts and sizes

### File Previews

| Extension | Preview |
|---|---|
| `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp` | Inline `<img>` |
| `.pdf` | `<iframe>` PDF viewer |
| `.wav`, `.mp3`, `.ogg`, `.m4a`, `.flac`, `.aac` | `<audio controls>` player |
| `.txt`, `.log`, `.csv` | Text viewer |
| `.json` | Syntax-highlighted JSON |
| `.docx`, `.xlsx`, `.pptx`, `.zip` | Download button |
| Keylog files | Special keylog renderer |
| Credential files | Table view (URL/Username/Password) |

### Keylog Renderer

Converts raw keylog text with special key notations into readable format:

| Raw | Display |
|---|---|
| `[ENTER]`, `[RET]` | `↵` |
| `[BACKSPACE]`, `[BS]` | `⌫` |
| `[DELETE]`, `[DEL]` | `←Del` |
| `[TAB]` | `⇥` |
| `[CTRL+C]` | `^C` |
| `[WIN]` | `❖` |
| `[SHIFT]` | `⇧` |

Window title changes rendered as `── WINDOW: title · timestamp ──` separators.

### Credential Table

Credential JSON files are rendered as a sortable table:

| URL | Username | Password |
|---|---|---|
| https://... | user@example.com | hunter2 |

### Global Search

- Search box at the top searches all filenames across all sessions
- First 200 results shown
- Click result to navigate directly to that file

### Keyboard Navigation

- Arrow Up/Down: move between files in the current category
- Enter: open selected file

### Resizable Sidebar

Drag the right edge of the sidebar to resize.

---

## Implementation Notes

- Uses **zip.js** (inlined into the HTML, no network) with `ZipReader + BlobReader(file)` for browser-side ZIP reading
- No files are uploaded anywhere — everything stays local
- The viewer works directly from `file://` without external assets
- Audio/PDF previews use blob URLs from extracted file bytes
- Thumbnails are generated in-browser using `<canvas>` for image files

---

## Loading Large Archives

Archives with thousands of files load progressively:
- ZIP central directory is read first (fast)
- File entries are populated into the tree without extracting
- Files are only extracted (decompressed) when opened

For very large archives (100k+ files), initial tree build may take a few seconds.
