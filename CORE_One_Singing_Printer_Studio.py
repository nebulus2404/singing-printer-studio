# -*- coding: utf-8 -*-
import os
import re
import sys
import math
import zlib
import struct
import base64
import ctypes
import threading
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    import winsound
except ImportError:
    winsound = None

# --- 64-Bit-sichere Windows Drag & Drop API & echter Desktop-Pfad ---
WM_DROPFILES = 0x0233
GWL_WNDPROC = -4
LRESULT = ctypes.c_ssize_t

shell32 = ctypes.windll.shell32
user32 = ctypes.windll.user32

shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
shell32.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
shell32.DragQueryFileW.restype = wintypes.UINT
shell32.DragFinish.argtypes = [wintypes.HANDLE]

user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_void_p
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
user32.SetWindowLongPtrW.restype = ctypes.c_void_p
user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.CallWindowProcW.restype = LRESULT

WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

def get_real_desktop_dir():
    try:
        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        if shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0 and os.path.isdir(buf.value):
            return buf.value
    except Exception:
        pass
    od = os.environ.get("OneDrive")
    if od and os.path.isdir(os.path.join(od, "Desktop")):
        return os.path.join(od, "Desktop")
    fallback = os.path.join(os.path.expanduser("~"), "Desktop")
    return fallback if os.path.isdir(fallback) else os.getcwd()

# --- Musik- & G-Code-Engine ---
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def midi_to_freq(midi_note):
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))

def name_to_freq(name):
    if not name or name == "REST":
        return 0.0
    m = re.match(r"^([A-G]#?)(-?\d+)$", name.strip().upper())
    if not m:
        return 0.0
    idx = NOTE_NAMES.index(m.group(1))
    octave = int(m.group(2))
    return midi_to_freq((octave + 1) * 12 + idx)

# --- Integrierte Basis-Klassiker (Fallback falls Pakete nicht im selben Ordner liegen) ---
BUILTIN_SONGS = {
    "Super Mario (Vollstaendig)": ("Super_Mario", 185, "LEVEL ABGESCHLOSSEN!", "mario", [
        ("E5+C4", 0.5, "SUPER MARIO BROS!"), ("E5+C4", 0.5, None), ("REST", 0.5, None),
        ("E5+C4", 0.5, None), ("REST", 0.5, None), ("C5+G3", 0.5, None),
        ("E5+C4", 1.0, None), ("G5+G3", 1.0, "Let's-a go!"), ("REST", 1.0, None), ("G4+G2", 1.0, None),
        ("C5+E3", 1.0, "Welt 1-1 Start!"), ("REST", 0.5, None), ("G4+C3", 1.0, None), ("REST", 0.5, None),
        ("E4+G2", 1.0, None), ("REST", 0.5, None), ("A4+F3", 0.75, "Muenzblock! *DING*"),
        ("B4+G3", 0.75, None), ("A#4+F#3", 0.5, None), ("A4+F3", 1.0, None),
        ("G4+C3", 0.67, "Super Pilz!"), ("E5+G3", 0.67, None), ("G5+C4", 0.67, None),
        ("A5+F4", 1.0, None), ("F5+D4", 0.5, None), ("G5+E4", 0.5, None),
        ("REST", 0.5, None), ("E5+C4", 0.75, None), ("C5+A3", 0.5, None),
        ("D5+B3", 0.5, None), ("B4+G3", 1.0, None),
        ("REST", 0.5, None), ("D#5+G#3", 1.0, "Ziel erreicht!"), ("REST", 0.5, None),
        ("D5+G3", 1.0, None), ("REST", 0.5, None), ("C5+C3", 1.5, "WOO-HOO!"),
    ]),
    "Tetris (Vollstaendig)": ("Tetris", 152, "HIGH SCORE!", "tetris", [
        ("E5+E3", 1.0, "TETRIS THEME"), ("B4+E3", 0.5, None), ("C5+E3", 0.5, None),
        ("D5+D3", 1.0, None), ("C5+D3", 0.5, None), ("B4+D3", 0.5, None),
        ("A4+A2", 1.0, "Block faellt..."), ("A4+A2", 0.5, None), ("C5+A2", 0.5, None),
        ("E5+A3", 1.0, None), ("D5+A3", 0.5, None), ("C5+A3", 0.5, None),
        ("B4+G#2", 1.5, "Reihe voll!"), ("C5+G#2", 0.5, None),
        ("D5+E3", 1.0, None), ("E5+E3", 1.0, None),
        ("C5+A2", 1.0, None), ("A4+A2", 1.0, None), ("A4+A2", 2.0, "GAME OVER!"),
    ]),
    "Star Wars (Vollstaendig)": ("Star_Wars", 106, "DIE MACHT SEI MIT DIR!", "starwars", [
        ("G4+G2", 1.0, "IMPERIALER MARSCH"), ("G4+G2", 1.0, None), ("G4+G2", 1.0, None),
        ("D#4+D#2", 0.75, "DUN-DUN-DUN!"), ("A#4+A#2", 0.25, None), ("G4+G2", 1.0, None),
        ("D#4+D#2", 0.75, None), ("A#4+A#2", 0.25, None), ("G4+G2", 2.0, "Darth Vader"),
    ]),
    "Harry Potter (Vollstaendig)": ("Harry_Potter", 134, "MISCHIEF MANAGED!", "harrypotter", [
        ("B4+E3", 0.5, "HOGWARTS EXPRESS"), ("E5+G3", 0.75, None), ("G5+B3", 0.25, None),
        ("F#5+A#3", 0.5, None), ("E5+G3", 1.0, "Hedwig's Theme"), ("B5+B3", 0.5, None),
        ("A5+A3", 1.5, None), ("F#5+F#3", 1.5, None),
    ]),
    "Jingle Bells (Vollstaendig)": ("Jingle_Bells", 142, "FROHE WEIHNACHTEN!", "xmas", [
        ("B4+G3", 0.5, "JINGLE BELLS!"), ("B4+G3", 0.5, None), ("B4+D3", 1.0, None),
        ("B4+G3", 0.5, "JINGLE BELLS!"), ("B4+G3", 0.5, None), ("B4+D3", 1.0, None),
        ("B4+G3", 0.5, "Jingle all"), ("D5+B3", 0.5, None), ("G4+G3", 0.75, "the way!"),
        ("A4+D3", 0.25, None), ("B4+G3", 2.0, None),
    ]),
}

def detect_category(filename):
    fn = filename.lower()
    if "paket_1" in fn or "gaming" in fn:
        return "Gaming & Retro"
    if "paket_2" in fn or "rock" in fn or "pop" in fn:
        return "Rock & Pop"
    if "paket_3" in fn or "party" in fn or "elektro" in fn:
        return "Party & Elektro"
    if "paket_4" in fn or "film" in fn or "serien" in fn:
        return "Film & Serien"
    if "paket_5" in fn or "weihnacht" in fn or "klassik" in fn:
        return "Weihnachten & Klassik"
    return "Weitere Songs"

def normalize_song_entry(entry):
    # Unterstuetzt sowohl 5er-Tupel (title, bpm, end_msg, theme, notes)
    # als auch 6er-Tupel (title, category, bpm, end_msg, theme, notes) aus den Paketen!
    if isinstance(entry, tuple):
        if len(entry) == 6:
            title, cat, bpm, end_msg, theme, notes = entry
            return cat, (title, bpm, end_msg, theme, notes)
        elif len(entry) == 5:
            return None, entry
    return None, None

def parse_songs_from_file(fpath, fallback_cat):
    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
        src = f.read()
    src = src.lstrip("\ufeff\x00")
    ns = {"__name__": "__song_pkg__", "__file__": fpath}
    exec(compile(src, fpath, "exec"), ns)

    raw_dict = None
    for val in ns.values():
        if isinstance(val, dict) and val:
            first_v = next(iter(val.values()))
            if isinstance(first_v, tuple) and len(first_v) in (5, 6):
                raw_dict = val
                break

    if not raw_dict:
        return {}

    grouped = {}
    for song_name, entry in raw_dict.items():
        cat, norm_entry = normalize_song_entry(entry)
        if norm_entry:
            target_cat = cat if cat else fallback_cat
            grouped.setdefault(target_cat, {})[song_name] = norm_entry
    return grouped

def load_all_song_packages(extra_dirs=None):
    search_dirs = []
    candidates = [
        os.path.dirname(os.path.abspath(__file__)),
        os.getcwd(),
        get_real_desktop_dir(),
        os.path.join(os.path.expanduser("~"), "Desktop"),
        os.path.join(os.path.expanduser("~"), "Downloads"),
    ]
    if os.environ.get("OneDrive"):
        candidates.append(os.path.join(os.environ["OneDrive"], "Downloads"))
    if extra_dirs:
        candidates = list(extra_dirs) + candidates

    for d in candidates:
        if d and os.path.isdir(d) and d not in search_dirs:
            search_dirs.append(d)

    categorized = {"Alle": {}}
    loaded_files = []
    errors = []
    seen_paths = set()
    self_path = os.path.abspath(__file__)

    for folder in search_dirs:
        try:
            entries = sorted(os.listdir(folder))
        except Exception:
            continue

        for fname in entries:
            fl = fname.lower()
            if not (fl.endswith(".py") or fl.endswith(".py.txt") or fl.endswith(".txt")):
                continue
            fpath = os.path.abspath(os.path.join(folder, fname))
            if fpath == self_path or fpath in seen_paths:
                continue
            if "paket" not in fl and "songs" not in fl:
                continue

            seen_paths.add(fpath)
            try:
                grouped = parse_songs_from_file(fpath, detect_category(fname))
                if grouped:
                    for cat_name, songs_map in grouped.items():
                        categorized.setdefault(cat_name, {}).update(songs_map)
                        categorized["Alle"].update(songs_map)
                    loaded_files.append(fname)
            except Exception as e:
                errors.append(f"{fname}: {e}")

    if not categorized["Alle"]:
        categorized["Basis-Klassiker"] = dict(BUILTIN_SONGS)
        categorized["Alle"] = dict(BUILTIN_SONGS)

    return categorized, loaded_files, errors

# --- Pixel-Art Sprites (16x16) ---
SPRITE_LIBRARY = {
    "mario": [
        "......RRRRR.....",
        ".....RRRRRRRRR..",
        ".....HHHSSHS....",
        "....HSHSSSHS....",
        "....HSHHSSSHHH..",
        "....HHSSSSHHHH..",
        "......SSSSSSS...",
        "...WW.RRRRO.RRWW",
        "..WWWWORRRORRRWW",
        "..WWWWOOOOOOOO..",
        "...WW.OOYOOOOY..",
        ".....OOOOOOOOOO.",
        "....OOOOOOOOOOOO",
        "...OOOO......OOO",
        "..HHHH........HH",
        ".HHHH..........H",
    ],
    "tetris": [
        "......TTTT......",
        "......TTTT......",
        "....TTTTTTTT....",
        "....TTTTTTTT....",
        "................",
        "..LLLL....JJJJ..",
        "..LLLL....JJJJ..",
        "..LLLLLLLLJJJJ..",
        "..LLLLLLLLJJJJ..",
        "................",
        "ZZZZ....OOOO....",
        "ZZZZZZZZOOOO....",
        "....ZZZZOOOO....",
        "................",
        "IIIIIIIIIIIIIIII",
        "IIIIIIIIIIIIIIII",
    ],
    "pac": [
        ".....YYYYYY.....",
        "...YYYYYYYYYY...",
        "..YYYYYYYYYYYY..",
        ".YYYYYYYYYYYY...",
        ".YYYYYYYYYY.....",
        "YYYYYYYY........",
        "YYYYYY..........",
        "YYYYYY.....WW...",
        "YYYYYY.....WW...",
        "YYYYYYYY........",
        ".YYYYYYYYYY.....",
        ".YYYYYYYYYYYY...",
        "..YYYYYYYYYYYY..",
        "...YYYYYYYYYY...",
        ".....YYYYYY.....",
        "................",
    ],
    "trophy": [
        "................",
        "...YYYYYYYYYY...",
        "..YYYYYYYYYYYY..",
        ".YY.YYYYYYYY.YY.",
        ".YY.YYYYYYYY.YY.",
        "..YY.YYYYYY.YY..",
        "...YYYYYYYYYY...",
        ".....YYYYYY.....",
        "......YYYY......",
        "......YYYY......",
        ".....YYYYYY.....",
        "....YYYYYYYY....",
        "...HHHHHHHHHH...",
        "..HHHHHHHHHHHH..",
        "................",
        "................",
    ],
    "note_orange": [
        ".......OOOOOO...",
        ".......OOOOOOO..",
        ".......OO...OO..",
        ".......OO...OO..",
        ".......OO...OO..",
        ".......OO.......",
        ".......OO.......",
        ".......OO.......",
        "....OOOOO.......",
        "..OOOOOOO.......",
        ".OOOOOOOO.......",
        ".OOOOOOOO.......",
        "..OOOOOOO.......",
        "....OOOOO.......",
        "................",
        "................",
    ],
    "note_cyan": [
        "....CCCCCCCCCC..",
        "....CCCCCCCCCC..",
        "....CC......CC..",
        "....CC......CC..",
        "....CCCCCCCCCC..",
        "....CC......CC..",
        "....CC......CC..",
        "....CC......CC..",
        "..CCCC....CCCC..",
        ".CCCCC...CCCCC..",
        ".CCCCC...CCCCC..",
        "..CCCC....CCCC..",
        "................",
        "................",
        "................",
        "................",
    ],
    "synthwave": [
        ".....YYYYYY.....",
        "...YYYYYYYYYY...",
        "..YYYYYYYYYYYY..",
        ".OOOOOOOOOOOOOO.",
        ".RRRRRRRRRRRRRR.",
        "PPPPPPPPPPPPPPPP",
        "................",
        "CCCCCCCCCCCCCCCC",
        "..CC..CC..CC..CC",
        "CCCCCCCCCCCCCCCC",
        ".CC...CC...CC...",
        "CCCCCCCCCCCCCCCC",
        "CC....CC....CC..",
        "CCCCCCCCCCCCCCCC",
        "................",
        "................",
    ],
    "soul": [
        "................",
        "................",
        "..RRRR....RRRR..",
        ".RRRFRR..RRRRRR.",
        "RRWFRRRRRRRRRRRR",
        "RRFRRRRRRRRRRRRR",
        "RRRRRRRRRRRRRRRR",
        ".RRRRRRRRRRRRRR.",
        "..RRRRRRRRRRRR..",
        "...RRRRRRRRRR...",
        "....RRRRRRRR....",
        ".....RRRRRR.....",
        "......RRRR......",
        ".......RR.......",
        "................",
        "................",
    ],
    "cacodemon": [
        "..WW........WW..",
        "...W........W...",
        ".......MM.......",
        "....MMMRRMMM....",
        "...MMRRWWRRMM...",
        "..MMRRWGGWRRMM..",
        "..MRRWGKKGWRRM..",
        "..MRRWWKKWWRRM..",
        ".MRRRRWWWWRRRRM.",
        ".MRRRRRRRRRRRRM.",
        "..MKWKWKWWKWKM..",
        "..MKWKWKKWKWKM..",
        "..MKKKKKKKKKKM..",
        "...KKWKWKKWKK...",
        "....MMMRRMMM....",
        ".......MM.......",
    ],
    "pokeball": [
        "................",
        "....KKKKKKKK....",
        "...KKFRRRRRKK...",
        "..KRFRRRRRRRRK..",
        ".KKFRRRRRRRRRKK.",
        ".KRRRRRKKRRRRRK.",
        ".KRRRRKWWKRRRRK.",
        ".KKKKKWWWWKKKKK.",
        ".KKKKKWWWWKKKKK.",
        ".KWWWWKWWKWWWWK.",
        ".KWWWWWKKWWWWWK.",
        ".KKWWWWWWWWWWKK.",
        "..KWWWWWWWWWWK..",
        "...KKWWWWWWKK...",
        "....KKKKKKKK....",
        "................",
    ],
    "ring": [
        "................",
        ".....QQQQQQ.....",
        "...QWYYYYYYQQ...",
        "..QWWYQQQQYYQO..",
        "..WWQQ....QQYO..",
        ".QYYQ......QYYO.",
        ".QYQ........QYO.",
        ".QYQ........QYO.",
        ".QYQ........QYO.",
        ".QYQ........QYO.",
        ".QYYQ......QYYO.",
        "..QYQQ....QQYO..",
        "..QQYYQQQQYYQO..",
        "...OOYYYYYYYO...",
        ".....OOOOOO.....",
        "................",
    ],
    "kirby": [
        "................",
        "................",
        "......FFFF......",
        "....FFFFFFFF....",
        "...FFFFFFFFFF...",
        "..FFFWBFFWBFFF..",
        "..FFFBBFFBBFFF..",
        ".FFFFKKFFKKFFFF.",
        "FFFFFKKFFKKFFFFF",
        "FFFFFFFFFFFFFFFF",
        ".FFRFFFRRFFFRFF.",
        "..PFFFFRRFFFFP..",
        "...PFFFFFFFFP...",
        ".RRRRRRFFRRRRRR.",
        ".RRRRRRPPRRRRRR.",
        "..RRRR....RRRR..",
    ],
    "castle": [
        "................",
        "...........Y....",
        "..........YY....",
        "..........YY....",
        "..TT......YYTTY.",
        ".V.V.......VYV..",
        ".V.V.......V.V..",
        ".VVVVV.V.V.VVVV.",
        ".VVVVV.V.V.VVVV.",
        ".VYVVVVVVVVVYVV.",
        ".VVVVTVKKVTVVVV.",
        ".VVVVVKKKKVVVVV.",
        ".VYVVVKKKKVVYVV.",
        ".VVVVVKKKKVVVVV.",
        ".VVVVVKKKKVVVVV.",
        "DDDDDDDDDDDDDDDD",
    ],
    "banana": [
        "................",
        "................",
        "..............H.",
        "............QHH.",
        "............QHH.",
        "............HHH.",
        "............QYY.",
        "............QYY.",
        "..........W.QYY.",
        "...........QYYY.",
        "..........QWYYY.",
        ".........QQYYYY.",
        ".QQ....QQQYYYYY.",
        "..QQQQQQYYYYYY..",
        "...YYYYYHHYYY...",
        "....YYYYYYYY....",
    ],
    "spartan": [
        "................",
        "......GEEG......",
        "....GGGEEGGG....",
        "...GGGGEEGGGG...",
        "..GGGGGGGGGGGG..",
        "..GYYYYYYYYYYG..",
        "..GQYYYQQQQQQG..",
        "..GQQQQQQQYQQG..",
        "..GQQQQQQQQQQG..",
        ".EEGQQQQQQQQGEE.",
        ".EEGGGQQQQGGGEE.",
        ".EEGGGGEEGGGGEE.",
        ".EEGGGGEEGGGGEE.",
        "...GGEEEEEEGG...",
        "...GGEEEEEEGG...",
        "................",
    ],
    "horn_helmet": [
        "................",
        ".W.............W",
        ".WW...WWWW....W.",
        "..WWWAAAAAA..WW.",
        "..WWAAAAAAAAWW..",
        "...AAAAAAAAAA...",
        "...AAAAAAAAAA...",
        "...AKKKKKKKKA...",
        "..AAKKKKKKKKAA..",
        "..AAAAAKKAAAAA..",
        "..AAAAAKKAAAAA..",
        "..DDAAAKKAAADD..",
        "..DDAAAKKAAADD..",
        "..DDAAAKKAAADD..",
        "..DD........DD..",
        "................",
    ],
    "creeper": [
        "EgGGGGggGGGEggGG",
        "ggGGGGggGEGGggGG",
        "GGGGggGEGGggGGGG",
        "GGGGgEGGGGggGGGG",
        "GGKKKKGGggKKKKEg",
        "GEKKKKGGggKKKKgg",
        "ggKKKKggGGKKKKGG",
        "ggKKKKggEGKKKKGG",
        "GGGGggKKKKggGGGG",
        "GGGGEgKKKKggGGGE",
        "GGEgKKKKKKKKGEgg",
        "EGggKKKKKKKKGGgg",
        "ggGGKKKKKKKKggGG",
        "ggGGKKKKKKKKggGG",
        "GGGGKKGGGGKKGGGG",
        "GGGEggGGGGggGGEG",
    ],
    "usflag": [
        "................",
        "Y...............",
        "NNNNNNNNRRRRRRRR",
        "NWNWNWNNRRRRRRRR",
        "NNWNWNWNWWWWWWWW",
        "NWNWNWNNWWWWWWWW",
        "NNWNWNWNRRRRRRRR",
        "NNNNNNNNRRRRRRRR",
        "WWWWWWWWWWWWWWWW",
        "WWWWWWWWWWWWWWWW",
        "RRRRRRRRRRRRRRRR",
        "RRRRRRRRRRRRRRRR",
        "WWWWWWWWWWWWWWWW",
        "WWWWWWWWWWWWWWWW",
        "A...............",
        "A...............",
    ],
    "flame": [
        "........O.......",
        ".......OO.......",
        ".......OOO......",
        "......OOOO..O...",
        "......OOOOO.OO..",
        ".....OOOOOOOOO..",
        "....OOOOYOOOOO..",
        "....OOOYYYOOOO..",
        "....OOYYYYYOOO..",
        ".....OOYYYYOOO..",
        ".....OOOYYOOO...",
        "......OOOOOO....",
        "bbBBbbBBbbBBbbBB",
        "BBBBBBBBBBBBBBBB",
        "JJNNJJNNJJNNJJNN",
        "NNNNNNNNNNNNNNNN",
    ],
    "cassette": [
        "................",
        "................",
        "................",
        ".WWWWWWWWWWWWWW.",
        ".ADAAAAAAAAAADA.",
        ".AYYYYYYYYYYYYA.",
        ".AOOKKKOOOKKOOA.",
        ".AOOKWKOOKWWKOA.",
        ".AOOKWKOOKWWKOA.",
        ".AOOKKKOOOKKOOA.",
        ".AAAAAAAAAAAAAA.",
        ".AAADDDDDDDDAAA.",
        ".AAADKKDDKKDAAA.",
        ".DDDDDDDDDDDDDD.",
        "................",
        "................",
    ],
    "peppermint": [
        "................",
        "....MMMWWMMM....",
        "...MRRRRRWWRM...",
        "..MWWWWWRRWRRM..",
        ".MWWRRRRWWRWRWM.",
        ".MRRWWWWRWRWRWM.",
        ".MRWRRRRWWRWRWM.",
        ".RWWRWRWRWRWRWR.",
        ".RWRWRWRWRWRWWR.",
        ".MWRWRWWRRRRWRM.",
        ".MWRWRWRWWWWRRM.",
        ".MWRWRWWRRRRWWM.",
        "..MRRWRRWWWWWM..",
        "...MRWWRRRRRM...",
        "....MMMWWMMM....",
        "................",
    ],
    "rocket": [
        ".......RR.......",
        "......RRRR......",
        "......RRRR......",
        ".....RRRRRR.....",
        ".....WWWWWW.....",
        ".....WCCCCW.....",
        ".....WCCCCW.....",
        ".....WWWWWW.....",
        ".....WWWWWW.....",
        "...RRWWWWWWRR...",
        "..RRRWWWWWWRRR..",
        "..RRRAAAAAARRR..",
        "..RR.OOOOOO.RR..",
        ".....OYYYYO.....",
        "......OYYO......",
        ".......YY.......",
    ],
    "crown": [
        "................",
        "................",
        "..W..........W..",
        "..Y....WW....Y..",
        "..QY..YQQY..YQ..",
        "..QQY.QQQQ.YQQ..",
        "..QQQYQQQQYQQQ..",
        "..QQQQQQQQQQQQ..",
        "..QRQQQBQQQRQQ..",
        "..QQQQQQQQQQQQ..",
        "..OOOOOOOOOOOO..",
        "..OOOOOOOOOOOO..",
        "..HHHHHHHHHHHH..",
        "................",
        "................",
        "................",
    ],
    "bolt": [
        "..........YY....",
        ".........YY.....",
        ".C......WYY.....",
        "........WY......",
        ".......WWY......",
        "......YWW.......",
        ".....YWWWYYYY...",
        ".....YYYYYYYY...",
        "....YYYYYYYY....",
        "........YYY.....",
        ".......YYY....C.",
        ".......YY.......",
        ".......Y........",
        "..C...YY........",
        "......Y..QQQQQ..",
        "................",
    ],
    "tophat": [
        "................",
        "................",
        "....AAAAAAAA....",
        "....ADDDDDDD....",
        "....ADDDDDDD....",
        "....ADDDDDDD....",
        "....ADDDDDDD....",
        "....ADDDDDDD....",
        "....RRRRRRRR....",
        "....RRRRRRRR....",
        "....ADDDDDDD....",
        ".AAAAAAAAAAAAAA.",
        "DDDDDDDDDDDDDDDD",
        "DD.H........H.DD",
        ".HHHHH....HHHHH.",
        ".HHHHH....HHHHH.",
    ],
    "glove_box": [
        "................",
        ".....RRRRR......",
        "...RRRRRRRRR....",
        "..RWFRRRRRRRR...",
        "..RFFFRRRRRRR...",
        ".RRFFFRRRRRRRR..",
        ".MRRFRRRRRRRRR..",
        ".MRRRRRRRRRRRR..",
        ".MRRRRRRRRRRRRR.",
        ".MRMMMMMMMMRRR..",
        "..AAAAAAAAAAR...",
        "..WWWWWWWWWW....",
        "..WWAAAAAAWW....",
        "..WWWWWWWWWW....",
        "..AAAAAAAAAA....",
        "................",
    ],
    "glove_white": [
        "..............Q.",
        "Q.....WW.WW..QYQ",
        "YQ.WW.WW.WW...Q.",
        "Q..WW.WW.WW.WW..",
        "...WWAWWAWWAWW..",
        "...WW.WW.WW.WW..",
        "WW.WW.WW.WW.WW..",
        "WWWWWWWWWWWWWW..",
        "WWWWWWWWWWWWWW..",
        "WWWWWAWWAWWAWW.Q",
        ".WWWWWWWWWWWWWQY",
        "..WWWWWWWWWWWW.Q",
        "..WWWWWWWWWWWW..",
        ".QAADDDDDDDDAA..",
        "QYQAAAAAAAAAAA..",
        ".Q..............",
    ],
    "guitar": [
        "................",
        "..............AK",
        ".............KKA",
        ".............HKK",
        "............HUK.",
        "...........AUH..",
        "..........AUH...",
        "...RRR...AUH....",
        "...RMRR.HUH.....",
        "..MWRRRHUH......",
        "..MWRRRRH.......",
        ".MRRKKKRRR......",
        ".MRRRRRRRRR.....",
        "..MRKKKRRRR.....",
        "..MMRRRRRRR.....",
        "....M.RRRR......",
    ],
    "acacia": [
        "................",
        "...........OOO..",
        "..........OOYOO.",
        "..........OYYYO.",
        "....GGGGGGGGYYO.",
        ".GGGGGGGGGgGGGG.",
        ".GEEEEEEEGGGGGG.",
        ".GGGGGGGGGGGGGG.",
        "....GHGHHGHG....",
        "......HHHH......",
        ".......HH.......",
        ".......HH.......",
        ".......HH.......",
        "UUUUUUUUUUUUUUUU",
        "UUUUUUUUUUUUUUUU",
        "QQQQQQQQQQQQQQQQ",
    ],
    "piano": [
        "................",
        "................",
        "DDDDDDDDDDDDDDDD",
        "DWKKKKWAKKKKKKWD",
        "DWKKKKWAKKKKKKWD",
        "DWKKKKWAKKKKKKWD",
        "DWKKKKWAKKKKKKWD",
        "DWKKKKWAKKKKKKWD",
        "DWKKKKWAKKKKKKWD",
        "DWWAWAWAWAWAWAWD",
        "DWWAWAWAWAWAWAWD",
        "DWWAWAWAWAWAWAWD",
        "DWWAWAWAWAWAWAWD",
        "DDDDDDDDDDDDDDDD",
        "HH............HH",
        "HH............HH",
    ],
    "smiley": [
        "................",
        "....QQQQQQQQ....",
        "...QQYYYYYYQQ...",
        "..QYYYYYYYYYYQ..",
        ".QQKYYKYYKYYKQQ.",
        ".QYYKKYYYYKKYYQ.",
        ".QYYKKYYYYKKYYQ.",
        ".QYKYYKYYKYYKYQ.",
        ".QYYYYYYYYYYYYQ.",
        ".QYYYYYYYYYYYYQ.",
        ".QYKYKYKKYKYKYQ.",
        ".QQYKYKYRRRKYQQ.",
        "..QYYYYYRRRYYQ..",
        "...QQYYYYYYQQ...",
        "....QQQQQQQQ....",
        "................",
    ],
    "mustache": [
        "..KKKKKKKKKKKK..",
        "..KKKKKKKKKKKK..",
        "..KKKKKKKKKKKK..",
        ".KKKSSSSSSSSKKK.",
        ".KKKWSSSSSSWKKK.",
        ".KKKKKSSSSKKKKK.",
        ".SSSKKSSSSKKSSS.",
        ".SSSSSFFFFSSSSS.",
        ".SSSSSFFFFSSSSS.",
        ".SSKKKKSSKKKKSS.",
        ".SKKKKKKKKKKKKS.",
        ".KKKKSSKKSSKKKK.",
        ".KKSSSSSSSSSSKK.",
        "...SSSMMMMSSS...",
        "....SSSSSSSS....",
        "................",
    ],
    "truck": [
        "................",
        "................",
        "................",
        "........RRRRRRR.",
        "........RbbRbbR.",
        "........RbbRbbR.",
        "MMMMMMMMRbbRbbR.",
        "MMMMMMMMRRRRRRRR",
        "RRRRRRRRRRRRRRYY",
        "MRRRRRRRRRRRRRYY",
        "RRRKKRRRRRRKKRRR",
        "DDKKKKDDDDKKKKDD",
        ".KKAAKK..KKAAKK.",
        ".KKAAKK..KKAAKK.",
        "..KKKK....KKKK..",
        "UUUUUUUUUUUUUUUU",
    ],
    "zombie": [
        ".......E........",
        "..EEEEEEEEEEEE..",
        "..EEEEEEEEEEEE..",
        "..EEEEEEEEEEEE..",
        "..gEgEgggEggEg..",
        ".MMMMMMMMMMMMMM.",
        ".ggWKKWgggWKWgg.",
        ".ggWWWWgggWWWgg.",
        ".gggWWggggggggg.",
        ".gEgggggggggggg.",
        ".EEEggggggggggg.",
        "..EgKWKWKWKKgg..",
        "..EgKWKWKWKKgg..",
        "...gKKWKKKWKg...",
        "....gRggggRg....",
        ".....R..........",
    ],
    "dunes": [
        "................",
        "................",
        "AAAAA..OOO......",
        ".....OOOOOOO....",
        ".....OAAAAAO....",
        "....OOYYYYYOO...",
        "....OOYYYYYOO...",
        ".AAAAAYYYYUUO...",
        ".....OOYUUUUUU..",
        "U....OOUUUUUUUU.",
        "UUU..UUUUUUUUUUU",
        "UUUQQQQQUUUUUUQQ",
        "UUQQQQQQQUUUUQQQ",
        "HHHQQQQQQHHHHQQQ",
        "HHHHHQQQHHHHHHQQ",
        "HHHHHHHHHHHHHHHH",
    ],
    "hearts": [
        "................",
        "..FFFF....FFFF..",
        ".FFFFFF..FFFFFF.",
        "FFFWFFFFFFFFFFFF",
        "FFWWFFFFFFFFFFFF",
        "FFFFFFFFFFFFFFFF",
        ".FFFFFFFFFFFFFF.",
        "..FFFFFFFFFFFF..",
        "...FFFFFFFFFF...",
        "....FFFFFFTT.TT.",
        ".....FFFFTWTTTTT",
        "......FFFTTTTTTT",
        ".P.....FF.TTTTT.",
        "P.P........TTT..",
        ".P..........T...",
        "................",
    ],
    "badge": [
        "................",
        "................",
        ".......QQ.......",
        ".......QQ.......",
        ".......YY.......",
        "......QYYQ......",
        ".QQQQQQYYQQQQQQ.",
        "..QYYYYQQYYYYQ..",
        "...QYYQWQQYYQ...",
        "....QQQQQQQQ....",
        ".....YYQQYY.....",
        "....QYYQQYYQ....",
        "....QYQ..QYQ....",
        "....YQ....QY....",
        "...Q........Q...",
        "................",
    ],
    "soccer": [
        "................",
        ".....KKKKKK.....",
        "...KKWWAWWWKK...",
        "..KWWWWAWWWWWK..",
        "..KWWWWAWWWWWK..",
        ".KAAWWWKKWWWAAK.",
        ".KKAAWKKKKWAAWK.",
        ".KWWWKKKKKKWWWK.",
        ".KWWWWKKKKWWWWK.",
        ".KWWWWKKKKWWWWK.",
        ".KWWWAWWWWAWWWK.",
        "..KKAAWWWWAAKK..",
        "..KWAWWWWWWAWK..",
        "...KKWWWWWWKK...",
        ".....KKKKKK.....",
        "................",
    ],
    "ymca": [
        "................",
        "................",
        "................",
        "R.R.Y.Y.GGG..C..",
        "R.R.Y.Y.GGG..C..",
        "R.R.YYY.G...C.C.",
        "R.R.YYY.G...C.C.",
        ".R..YYY.G...CCC.",
        ".R..YYY.G...CCC.",
        ".R..Y.Y.G...C.C.",
        ".R..Y.Y.G...C.C.",
        ".R..Y.Y.GGG.C.C.",
        ".R..Y.Y.GGG.C.C.",
        "................",
        "AAAAAAAAAAAAAAA.",
        "................",
    ],
    "cactus": [
        ".......RP.......",
        "......GGGG......",
        "......gGGG......",
        "..gG..gGGE......",
        "..gW..gGGE......",
        "..gG..gWGE..GE..",
        "..gGGGgGGE..WE..",
        "..GGGGgGGE..GE..",
        "......gGWEGGGE..",
        "......gGGEGGGE..",
        "......gWGE......",
        "......gGGE......",
        "...LLLLLLLLLL...",
        "....OOOOOOOO....",
        "....OOOOOOOO....",
        "....MMMMMMMM....",
    ],
    "maracas": [
        "................",
        "....RR.....Y....",
        "..RFFRRR.YWWYY..",
        "..FFRRRRYYWYYYY.",
        ".RRRRRRRYYYYYYY.",
        ".RRMMMMRYYQQQQY.",
        "..RRRRRRYYYYYYY.",
        "..RMRRRRUYYQYY..",
        "....RR.UUU.Y....",
        ".......UUU......",
        "......UUUUU.....",
        ".....UUU.UUU....",
        "....UUU...UUU...",
        "....UUU...UUU...",
        "..HUUU.....UUH..",
        "...UU.......UU..",
    ],
    "cowboy_hat": [
        "................",
        "................",
        "................",
        "................",
        ".....U...HH.....",
        ".....UHHHHH.....",
        ".....UHHHHH.....",
        ".....UHHHHH.....",
        "UU..RRRRRRRR..UU",
        "UU..RRRRRRRR..UU",
        "UUUUUUUUUUUUUUUU",
        ".UUUUUUUUUUUUUU.",
        ".UHHHHHHHHHHHHU.",
        "....UUUUUUUU....",
        "................",
        "................",
    ],
    "bluehead": [
        "......YY........",
        ".....YY.........",
        "....BBBBBBBB....",
        "...BBbBBBBBBB...",
        "..BBbBBBBBBBBB..",
        "..BbWWWBBBWWBB..",
        ".BBWWWWWBWWWWBB.",
        ".BBWWKKWBWKKWBB.",
        ".BBWWKKWBWKKWBB.",
        ".BBBWWWBBBWWBBB.",
        ".BBBBBBBBBBBBBB.",
        "..BBNBBBBBBNBB..",
        "..BBBNNNNNNBBB..",
        "...BBBBBBBBBB...",
        "....BBBBBBBB....",
        "................",
    ],
    "headphones": [
        "................",
        "................",
        "....AAAAAAAA....",
        "...AAAAAAAAAA...",
        "..AAA......AAA..",
        "..AA........AA..",
        ".AA..........AA.",
        ".AA..........AA.",
        "TPP..........PPT",
        "TFPDD......DDPFT",
        "TFPDD......DDPFT",
        "TPPDD......DDPPT",
        "TPPDD......DDPPT",
        "TPP..........PPT",
        "................",
        "................",
    ],
    "coffin": [
        "................",
        ".....DDDDDD.....",
        "....DDHHHHDD....",
        "....DHUUUHHD....",
        "...DDHUQQUHDD...",
        "..DDHHUQQUHHDD..",
        "..DDHQQQQQQHDD..",
        "..DDHQQQQQQHDD..",
        "...DHHUQQUUHD...",
        "...DDHUQQUHHD...",
        "...DDHUQQUHDD...",
        "....DHUQQUHD....",
        "....DHUUUUHD....",
        "....DDHHHHHD....",
        ".....DDDDDD.....",
        ".....DDDDDD.....",
    ],
    "equalizer": [
        "................",
        ".......WW.......",
        "................",
        ".......RR....WW.",
        "....WW.RR.......",
        ".......RR....RR.",
        "....RR.RR.WW.RR.",
        "....YY.YY....YY.",
        ".WW.YY.YY.YY.YY.",
        "....YY.YY.YY.YY.",
        ".YY.YY.YY.YY.YY.",
        ".GG.GG.GG.GG.GG.",
        ".GG.GG.GG.GG.GG.",
        ".GG.GG.GG.GG.GG.",
        ".GG.GG.GG.GG.GG.",
        "AAAAAAAAAAAAAAAA",
    ],
    "disco": [
        ".......A....YW..",
        ".......A....W...",
        ".YW....A........",
        ".W....bbAA...YW.",
        "....AACCWWbb.W..",
        "...bAACCWWbbD...",
        "..CCWWbbAACCWD..",
        "..CCWWbbAACCWW..",
        "..bbAACCWWbbAAD.",
        "..bbAACCWWbbAAD.",
        "..CCWWbbAACCWWD.",
        "..CCWWbbAACCWW..",
        "..bbAACCWWbbADYW",
        ".YWbAACCWWbbD.W.",
        ".W..DWbbAACD....",
        ".....DDDDDD.....",
    ],
    "conga": [
        "................",
        "................",
        "................",
        "...QQQWWWWQQQ...",
        "..QWWWWWWWWWWQ..",
        "..QWWAAAAAAWWQ..",
        "...QQQWWWWQQQ...",
        "...OOOOOOOOOH...",
        "...HMOOOOOOMH...",
        "...HMOOOOOOMH...",
        "..QQQQQQQQQQQQ..",
        "...HHHHHHHHHH...",
        "....HHHHHHHH....",
        "...QQQQQQQQQQ...",
        "....HHHHHHHH....",
        "................",
    ],
    "starwars": [
        "................",
        ".....ADDDDD.....",
        "....ADDDDDDD....",
        "...DDDDDDDDDD...",
        "..AAAAAAAAAAAA..",
        "..DDDDDDDDDDDD..",
        ".DKKKKKDDKKKKKD.",
        ".DKRRRKDDKRRRKD.",
        ".DKKKKKKKKKKKKD.",
        ".DDDDDDKKDDDDDD.",
        "..DDKKKKKKKKDD..",
        "..DDADDDDDDDDD..",
        "...DDDDDDDDDD...",
        ".....DADADA.....",
        ".....DADADA.....",
        "RRRRRRRRRRRRRRRR",
    ],
    "harrypotter": [
        "................",
        "............W...",
        "...WWWWWWWWWW...",
        "....WWWWWWWW....",
        "....YYYWWYYY....",
        "...WKKYYYKKYW...",
        ".WWYYKYYYYKYYWW.",
        ".WWWYKYYYYKYWWW.",
        "WWWWWYYOOYYWWWWW",
        "WWWWWWWOOWWWWWWW",
        "WWWWWWWWWWWWWWWW",
        ".WWWWAWWWWAWWWW.",
        ".WWWAAAAAAAAWWW.",
        "....AAAAAAA.....",
        ".......A........",
        "................",
    ],
    "jolly": [
        "................",
        "................",
        "...RRRRRWRRRR...",
        "...RRWRRRRRRRRRR",
        "...RRRRRRRRRRRR.",
        "...RRRRRRRRRR.R.",
        "...WKRKWWKRKW...",
        "...WKKKWWKKKW...",
        "...WKKKWWKKKW...",
        "...WWWWKKWWWW...",
        "WW..WWWWWWWW..WW",
        ".AA..WWKKWW..AA.",
        "...AAWKWWKWAA...",
        "......AAAA......",
        "...AAAA..AAAA...",
        "WWA..........AWW",
    ],
    "sword": [
        ".......WW.......",
        ".......WAA......",
        ".......WAD......",
        ".......WAD......",
        ".......WAD......",
        ".......WAD......",
        ".......WAD......",
        ".......WAD......",
        ".......WAD......",
        ".......W.D......",
        "..QQQQQRRQQQQQ..",
        "..QQQQQQQQQQQQ..",
        "..QQ...HH...QQ..",
        ".......UH.......",
        ".......HH.......",
        "......QQQQ......",
    ],
    "trex": [
        "................",
        "................",
        ".GGGgggggGG.....",
        "EEGGGGGGGYKKG...",
        "EEGGGGGGGYYYGGG.",
        "EEEggggggggGGGK.",
        "EEEggggggggGGGK.",
        "EEEEgggggggGGGGG",
        "EEEEGGGGGGGGGGGG",
        "EE.EEWEWEWEWEWE.",
        "...EEWEWEWEWEW..",
        "..EEE....EEEEE..",
        "..EEE....EEE....",
        "..EEE....EEE....",
        "..EEE....EEE....",
        ".UUUUU..UUUUU...",
    ],
    "fedora": [
        "................",
        "................",
        "................",
        "....UH....H.....",
        "....UHHHHHH.....",
        "....UHHHHHH.....",
        "....UHHHHHHH....",
        "...DUDDDDDDDD...",
        "...UUUUUUUUUU...",
        ".UUUUUUUUUUUUUU.",
        "UUUUUUUUUUUUUUUU",
        ".HHHHHHHHHHHHHH.",
        "...HHHHHHHHHH...",
        ".H.....H........",
        ".HH...HH........",
        "..HHHHH.........",
    ],
    "bomb": [
        "............OYYY",
        "............UYWY",
        ".........AAUUYYY",
        ".......D.AAA.R.O",
        "....DDDDDAAA....",
        "...DDDDDDDDK....",
        "..DDWAADDDDDK...",
        "..DDAAADDDDDD...",
        "..DDAAADDDDDDK..",
        ".DDDDDDDDDDDDK..",
        "..DDDDDDDDDDDK..",
        "..DDDDDDDDDDD...",
        "..DDDDDDDDDDK...",
        "...KDDDDDDDK....",
        "....KDDDDDK.....",
        "......KKK.......",
    ],
    "bond007": [
        "................",
        "................",
        ".WWWW.WWWW.QQQQ.",
        ".W..W.W..W....Q.",
        ".W..W.W..W...Q..",
        ".W..W.W..W...QQ.",
        ".W..W.W..W...Q..",
        ".W..W.W..W..Q...",
        ".WWWW.WWWW..Q...",
        "................",
        "................",
        ".AAAAAAAAAADDRR.",
        ".AAAAAAAAAAA.RR.",
        ".ADDA........R..",
        ".ADDA.........R.",
        "................",
    ],
    "panther": [
        "................",
        "..F..........F..",
        "..FFF......FFF..",
        "..FMFF...FFFMF..",
        "..FMFFFFFFFFMF..",
        "..FFFFFFFFFFFF..",
        "..MMMMMFFMMMMM..",
        ".FYYKKYFFYKKYYF.",
        ".FFFFFFFFFFFFFF.",
        ".FFFFFFFFFFFFFF.",
        ".FFFFpKKKKpFFFF.",
        ".FFFppKKKKppFFF.",
        "..FppppKKppppF..",
        "...FMMppppMMF...",
        "....FpMMMMpF....",
        "................",
    ],
    "rose": [
        "................",
        ".....MMMMMM.....",
        "....MMFRRRMM....",
        "....MFMRRMRM....",
        "...MRMRMRRMRM...",
        "...MRMMMRRMRM...",
        "...MRMRMRRMRM...",
        "....MRMRRMRM....",
        "....MMRRRRMM....",
        ".....EMMMME.....",
        ".......EE.......",
        ".......EE..GGG..",
        "...GG..EGGGGGG..",
        "...GGGGEE.GGG...",
        "....GG.EE...G...",
        ".......EE.......",
    ],
    "shield": [
        "................",
        "....RRRRRRRR....",
        "...RRRRWWRRRR...",
        "..RRRWWWWWWRRM..",
        ".RRRWWRRRRWWRRM.",
        ".RRWWRRBBRRWWRM.",
        ".RRWRRBBBBRRWRR.",
        ".RWWRBWWWWBRWWR.",
        ".RWWRBBWWBBRWWR.",
        ".RRWRRBWWBRRWRR.",
        ".RRWWRRBBRRWWRM.",
        ".RRRWWRRRRWWRRM.",
        "..RRRWWWWWWRRM..",
        "...MRRRWWRRRM...",
        "....MMRRRRMM....",
        "................",
    ],
    "ghostbusters": [
        "................",
        "....RRRRRRRR....",
        "..RRRR....RRR...",
        "..RRRWWWWWW.RR..",
        ".RRRRWWWWWW..RR.",
        ".RR.WKKWWKKW.RR.",
        ".R.AWKKWWKKWA.R.",
        ".R.AWKKWWKKWA.R.",
        ".R.AWWWWWWWWA.R.",
        ".R.AWWKKKKWWA.R.",
        ".RRAWWKKKKWWARR.",
        ".RRAWWWWWWWWARR.",
        "..RWW.WW.WWRRR..",
        "...RRR....RRRR..",
        "....RRRRRRRR....",
        "................",
    ],
    "waffle": [
        "................",
        "..QQQQQQQQQQQQ..",
        ".QUUHUUHUUHUUYQ.",
        ".QUYHUYHUYHUYUQ.",
        ".QHHHHHHHHHHHHQ.",
        ".QUUHUWWWWHUUYQ.",
        ".QUYHUYYYYHUYUQ.",
        ".QHHHHYYYYHHHHQ.",
        ".QUUHUYYYQHUUYQ.",
        ".QUYHUYHUYHUYUQ.",
        ".QHHHHHHHHHHHHQ.",
        ".QUUHUUHUUHUUYQ.",
        ".QUYHUYHUYHUYUQ.",
        ".QYUHYUHYUHYUUQ.",
        "..QQQQQQQQQQQQ..",
        "................",
    ],
    "kitt": [
        "................",
        "................",
        "................",
        "..DAAAAAAAAAAD..",
        "..DDDDDDDDDDDD..",
        "..DbbbbbbbbbDD..",
        "...bbbbbbbbbb...",
        "..bbbbbbbbbbbb..",
        "AAAAAAAAAAAAAAAA",
        "WWKMMRRRMMMMMKWW",
        "WWKKKFFFKKKKKKWW",
        "DDDDDDDDDDDDDDDD",
        "DAAAAAAAAAAAAAAD",
        ".KKKDDDDDDDDKKK.",
        ".KKK........KKK.",
        ".KKK........KKK.",
    ],
    "donut": [
        "................",
        "....UFFFFFFU....",
        "...FFFRFFWFFF...",
        "..UFFWFFFFCFFU..",
        ".UFFYFFUUFFFFFU.",
        ".UFWFFU..UWFWFU.",
        ".FFFFUW...UFFFF.",
        ".FFFF......FFBF.",
        ".FGFFW.....FFFF.",
        ".UFWFF....FFWFU.",
        ".UFFFFF..FFCFFU.",
        ".UUFFWFFFFFFFUU.",
        "..HFFFFYFWFFFH..",
        "...HHFFFFFFHH...",
        "....HHHHHHHH....",
        "................",
    ],
    "bell": [
        ".......QQ.......",
        ".....QQQQQQ.....",
        "....QQQQQQQQ....",
        "...QQWQQQQYQQ...",
        "...QQYQQQQYQQ...",
        "...QQYQQQQYQQ...",
        "...QQQQQQQQQQ...",
        "..QQQQQQQQQQQQ..",
        "..QQQQQQQQQQQQ..",
        ".QQQQQQQQQQQQQQ.",
        "QQQQQQQQQQQQQQQQ",
        "OOOOOOOOOOOOOOOO",
        "...HHHHHHHHHH...",
        "....HHHHHHHH....",
        "......HHHH......",
        "......HHHH......",
    ],
    "present": [
        "................",
        ".....GG...GG....",
        "....G..G.G..G...",
        "...GG..G.G..GG..",
        "...GGG.GGG.GGG..",
        "....GGGGGGGGG...",
        ".MMMMMMGGMMMMMM.",
        ".MFMMMMYYMMMMMM.",
        ".RFRRRRYYRRRRRR.",
        ".RFRRRRYYRRRRRR.",
        ".YFYYYYYYYYYYYY.",
        ".YFYYYYYYYYYYYY.",
        ".RFRRRRYYRRRRRR.",
        ".RFRRRRYYRRRRRR.",
        ".MMMMMMYYMMMMMM.",
        "................",
    ],
    "xmas": [
        ".......YY.......",
        "......YYYY......",
        ".......GG.......",
        "......GGGG......",
        ".....GGRGGG.....",
        "....GGGGGGGG....",
        "...GGGGYGGGGG...",
        "..GGGGGGGGGGGG..",
        "...GGGGGGGGGG...",
        "..GGGGGBGGGGGG..",
        ".GGGGGGGGGGGGGG.",
        "GGGGRGGGGGGYGGGG",
        "GGGGGGGGGGGGGGGG",
        ".......HH.......",
        ".......HH.......",
        "......HHHH......",
    ],
    "star": [
        "...............W",
        "W...............",
        ".......QQ.......",
        ".......QQ.......",
        ".......YY.......",
        "......QYYQ......",
        ".QQQQQYYYYQQQQQ.",
        "..QYYYYWWYYYYQ..",
        "...QYYYWYYYYQ...",
        "....QYYYYYYQ....",
        ".....YYYYYY.....",
        "....QYYYYYYQ....",
        "....QYQQQQYQ....",
        "....YQ....QY....",
        ".W.QQ......QQ.W.",
        "................",
    ],
    "santa_hat": [
        "................",
        "................",
        "................",
        "......RRRRR.....",
        "......RRRMRRR...",
        ".....MRRRMRRWWWW",
        ".....MRRRMRRWWWA",
        "....RMRRRMRRWWAA",
        "....RMRRRMRRWAAA",
        "...RRMRRRMRRR...",
        "...RRMRRRMRRR...",
        ".WWWWWWWWWWWWWW.",
        "WWWWWWWWWWWWWWWW",
        "WWWWWWWWWWWWWWWW",
        ".AAAAAAAAAAAAAA.",
        "................",
    ],
    "bell_holly": [
        "................",
        ".......QQ.......",
        "......QQQQ......",
        ".....QQYYQQ.....",
        ".....QQYYQQ.....",
        ".....QQQQQQ.....",
        "....QQQQQQQQ....",
        "...QQQQQQQQQQ...",
        "...QQQQQQQQQQ...",
        "..OOOOOOOOOOOO..",
        ".......HH.......",
        "..EEE.......EEE.",
        "..GGEEEFRGEEEGG.",
        "...GGG.RR.GGGG..",
        "...GGR....R.GG..",
        "................",
    ],
    "snowflake": [
        ".......WW.......",
        ".b...W.bbW....b.",
        "..b...WbW....b..",
        "...b...Wb...b...",
        "....b..bb..b....",
        ".W...b.bb.b.....",
        "..W...bWWb....W.",
        "WbbWbbWWWWbbbWbW",
        "WbWbbbWWWWbbWbbW",
        ".W....bWWb...W..",
        ".....b.bb.b...W.",
        "....b..bb..b....",
        "...b...bW...b...",
        "..b....WbW...b..",
        ".b....Wbb.W...b.",
        ".......WW.......",
    ],
    "candy_cane": [
        "................",
        ".....WWRRWWG.R..",
        "....WWRRWWRR....",
        "...WWRRWWRRWW...",
        "...WRR....WWR...",
        "...RRW....WRR...",
        "...RWW....RRW...",
        "...WWR....RWW...",
        "...WRR..........",
        "...RRW..........",
        "...RWW..........",
        "...WWR..........",
        "...WRR..........",
        "...RRW..........",
        "...RWW..........",
        "...MMM..........",
    ],
    "wreath": [
        "................",
        "....GgRGEGGG....",
        "...EGGEGGGgGG...",
        "..GGgGGGEGGERG..",
        ".GERGGE..gGGGEG.",
        ".GGgE......EGGg.",
        ".GEGG......GEGG.",
        ".GgE........GgE.",
        ".EGG........EGG.",
        ".gGEG......GgRG.",
        ".ERGE......EGGG.",
        ".GEGGGE..EGgGEG.",
        "..GRRgGMMGGERG..",
        "...RRRRMMRRRR...",
        "...RRRGMMGERR...",
        "...R............",
    ],
    "beethoven": [
        "................",
        "....A...A...A...",
        "....AA.AAA.AA...",
        "....AAAAAAAAA...",
        ".AAAAAAAAAAAAAAA",
        ".AAAAAAAAAAAAAAA",
        ".AAAKKKSSKKKAAAA",
        ".AASWWSSSSWWSAAA",
        ".AASSKSSSSKSSAAA",
        "..ASSSSFFSSSSAA.",
        "..ASSSSFFSSSSA..",
        "...SSSSFFSSSS...",
        "..AAASSSSSSAAA..",
        "..AAASMMMMSAAA..",
        "..AAAWWRRWWAAA..",
        "..AAAWWRRWWAAA..",
    ],
    "eu_flag": [
        "................",
        "A...............",
        "BBBBBBBBBBBBBBBB",
        "BBBBBBBBBBBBBBBB",
        "BBBBBBYYBYBBBBBB",
        "BBBBBBBBBBBBBBBB",
        "BBBBYBBBBBBYBBBB",
        "BBBBBBBBBBBBBBBB",
        "BBBBYBBBBBBYBBBB",
        "BBBBYBBBBBBYBBBB",
        "BBBBBBBBBBBBBBBB",
        "BBBBBBYBYYBBBBBB",
        "BBBBBBBBBBBBBBBB",
        "BBBBBBBBBBBBBBBB",
        "A...............",
        "A...............",
    ],
    "turk_flag": [
        "................",
        "A...............",
        "RRRRRRRRRRRRRRRR",
        "RRRRRRRRRRRRRRRR",
        "RRRRRWWWWRRRRRRR",
        "RRRRWWRRRRRRRRRR",
        "RRRWWRRRRRRWRRRR",
        "RRRWWRRRRRWWWRRR",
        "RRRWWRRRRRRWRRRR",
        "RRRWWRRRRRWRWRRR",
        "RRRRWWRRRRRRRRRR",
        "RRRRRWWWWRRRRRRR",
        "RRRRRRRRRRRRRRRR",
        "RRRRRRRRRRRRRRRR",
        "A...............",
        "A...............",
    ],
    "moon": [
        "..............b.",
        ".............bWb",
        ".....YQ....b..b.",
        "...YYQ....bWb...",
        "...YQQ.....b....",
        "..YYQ...........",
        "..YYQ...........",
        ".YYYQ...........",
        ".YYYQ........b..",
        ".YYYQQ......bWb.",
        "..YYYQ.......b..",
        "..YYYYQQ........",
        "...YYYYQQbQQQ...",
        "...YYYYYbWbQY...",
        ".....YYYYbY.....",
        "................",
    ],
    "troll": [
        "................",
        "..HHHHHHHHHHHH.W",
        ".WHHHHHHHHHHHHW.",
        ".WHHHHHHHHHHHHW.",
        ".WWGHGGGGGGHGWW.",
        "..GGGGGGGGGGGG..",
        "..GKKKKGGKKKKG..",
        ".GGGYKGGGGYKGGG.",
        ".GGGYYGggGYYGGG.",
        ".GGGGGggggGGGGG.",
        ".GGGGGEggEGGGGG.",
        "..GGGGggggGGGG..",
        "..GGWGWggWGWGG..",
        "...KWKKKKKKWK...",
        "....GGGGGGGG....",
        "................",
    ],
    "violin": [
        ".....OHHH.......",
        ".....HHHH....WU.",
        "......KK......U.",
        "......KK......U.",
        "......AK......U.",
        "....HHAKHH....U.",
        "....HHAKHH....U.",
        "...KHHAHHK....U.",
        "...KHHAHHK....U.",
        "...HHHAHHHH...U.",
        "...HHHAHHHH...U.",
        "..HKOHAHHKHH..U.",
        "...KHOAHHKH...U.",
        "...HHOAHHHH...KK",
        "....HKKKKH....KK",
        "................",
    ],
    "zelda": [
        "................",
        "........W.......",
        ".......YYY......",
        ".......YYY......",
        "......YQYQY.....",
        "......YYYYY.....",
        ".....YYYYYYY....",
        "................",
        "....W.......W...",
        "...YYY.....YYY..",
        "...YYY.....YYY..",
        "..YQYQY...YQYQY.",
        "..YYYYY...YYYYY.",
        ".YYYYYYY.YYYYYYY",
        "................",
        "................",
    ],
}

SPRITE_PALETTE = {
    ".": (24, 26, 30),
    "R": (250, 50, 40),
    "H": (107, 58, 20),
    "S": (255, 208, 160),
    "W": (255, 255, 255),
    "O": (250, 104, 49),
    "B": (36, 107, 255),
    "Y": (255, 230, 0),
    "T": (180, 60, 240),
    "L": (255, 140, 20),
    "J": (40, 100, 255),
    "Z": (240, 40, 60),
    "I": (0, 220, 240),
    "C": (0, 220, 240),
    "G": (50, 210, 90),
    "D": (55, 60, 70),
    "P": (220, 50, 180),
    "K": (10, 10, 14),
    "A": (170, 175, 185),
    "N": (20, 40, 110),
    "E": (20, 110, 50),
    "F": (255, 150, 200),
    "M": (140, 20, 30),
    "V": (110, 60, 200),
    "U": (230, 190, 110),
    "Q": (240, 180, 20),
    "g": (130, 235, 110),
    "b": (130, 190, 255),
    "p": (255, 200, 225),
}

def pick_theme_for_song(title_text, bpm=120, notes=None):
    t = title_text.lower()
    if any(k in t for k in ("mario", "nintendo", "luigi", "peach", "bowser")):
        return "mario"
    if any(k in t for k in ("tetris", "korobeiniki", "block")):
        return "tetris"
    if any(k in t for k in ("star wars", "starwars", "imperial", "vader", "jedi", "cantina")):
        return "starwars"
    if any(k in t for k in ("harry", "potter", "hedwig", "hogwarts")):
        return "harrypotter"
    if any(k in t for k in ("jingle", "xmas", "weihnacht", "christmas", "santa", "bell", "tannenbaum", "stille nacht", "schnee", "gloeckchen", "joy to")):
        return "xmas"
    if any(k in t for k in ("zelda", "link", "hyrule", "triforce")):
        return "zelda"
    if any(k in t for k in ("pac", "pacman", "arcade", "retro", "8bit", "8-bit")):
        return "pac"
    if any(k in t for k in ("smoke", "rock", "guitar", "ac/dc", "thunder", "nirvana", "guns", "queen", "alabama", "white stripes")):
        return "guitar"
    if any(k in t for k in ("zombie", "stadion", "champions", "eye of the tiger", "final countdown", "ymca")):
        return "trophy"

    custom_pool = ["note_orange", "note_cyan", "equalizer", "synthwave"]
    seed = sum(ord(ch) for ch in t) + int(bpm) + (len(notes) if notes else 0)
    return custom_pool[seed % len(custom_pool)]

def make_qoi_block(w, h, sprite_grid):
    out = bytearray(b"qoif") + struct.pack(">IIBB", w, h, 3, 0)

    margin_x = max(2, (w - (w // 16) * 16) // 2)
    margin_y = max(2, (h - (h // 16) * 16) // 2)
    scale = max(1, min((w - 2 * margin_x) // 16, (h - 2 * margin_y) // 16))
    off_x = (w - 16 * scale) // 2
    off_y = (h - 16 * scale) // 2

    prev = (0, 0, 0)
    run = 0

    for y in range(h):
        for x in range(w):
            if y < 2 or y >= h - 2 or x < 2 or x >= w - 2:
                px = (250, 104, 49)
            elif (off_x <= x < off_x + 16 * scale) and (off_y <= y < off_y + 16 * scale):
                sx = (x - off_x) // scale
                sy = (y - off_y) // scale
                px = SPRITE_PALETTE.get(sprite_grid[sy][sx], (24, 26, 30))
            else:
                px = (24, 26, 30)

            if px == prev:
                run += 1
                if run == 62:
                    out.append(0xC0 | (run - 1))
                    run = 0
            else:
                if run > 0:
                    out.append(0xC0 | (run - 1))
                    run = 0
                out += bytes((0xFE, px[0], px[1], px[2]))
                prev = px

    if run > 0:
        out.append(0xC0 | (run - 1))

    out += b"\x00\x00\x00\x00\x00\x00\x00\x01"
    b64 = base64.b64encode(bytes(out)).decode("ascii")
    return "\n".join(
        [f"; thumbnail_QOI begin {w}x{h} {len(b64)}"] +
        ["; " + b64[i:i+78] for i in range(0, len(b64), 78)] +
        ["; thumbnail_QOI end"]
    )

def midi_to_notes(path, polyphonic=True):
    with open(path, "rb") as f:
        data = f.read()
    _, _, ntrks, div = struct.unpack(">IHHH", data[4:14])
    pos, bpm, ev = 14, 120.0, []
    for _ in range(ntrks):
        if data[pos:pos+4] != b"MTrk":
            break
        tlen = struct.unpack(">I", data[pos+4:pos+8])[0]
        td, pos, idx, tick, run = data[pos+8:pos+8+tlen], pos + 8 + tlen, 0, 0, 0
        while idx < len(td):
            d = 0
            while True:
                b = td[idx]; idx += 1; d = (d << 7) | (b & 0x7F)
                if not (b & 0x80):
                    break
            tick += d; st = td[idx]
            if st < 0x80:
                st = run
            else:
                idx += 1
                if st < 0xF0:
                    run = st
            cmd = st & 0xF0
            if cmd in (0x80, 0x90):
                n, v = td[idx], td[idx+1]; idx += 2
                ev.append((tick, "on" if (cmd == 0x90 and v > 0) else "off", n))
            elif cmd in (0xA0, 0xB0, 0xE0):
                idx += 2
            elif cmd in (0xC0, 0xD0):
                idx += 1
            elif st == 0xFF:
                mt = td[idx]; idx += 1; ml = 0
                while True:
                    b = td[idx]; idx += 1; ml = (ml << 7) | (b & 0x7F)
                    if not (b & 0x80):
                        break
                if mt == 0x51 and ml == 3:
                    bpm = 60000000.0 / ((td[idx] << 16) | (td[idx+1] << 8) | td[idx+2])
                idx += ml

    ticks = sorted(set(x[0] for x in ev))
    ev_by_tick = {}
    for t, et, n in ev:
        ev_by_tick.setdefault(t, []).append((et, n))

    active = set()
    out = []
    title_label = re.sub(r"[:<>]", "", os.path.splitext(os.path.basename(path))[0])[:18]
    first_label_done = False

    for i in range(len(ticks) - 1):
        t_now, t_next = ticks[i], ticks[i+1]
        for et, n in ev_by_tick.get(t_now, []):
            if et == "on":
                active.add(n)
            else:
                active.discard(n)
        beats = (t_next - t_now) / float(div)
        if beats < 0.08:
            continue
        if not active:
            out.append(("REST", round(beats, 2), None))
        else:
            sorted_notes = sorted(active)
            top = sorted_notes[-1]
            while top < 60:
                top += 12
            while top > 88:
                top -= 12
            nm1 = f"{NOTE_NAMES[top % 12]}{(top // 12) - 1}"
            lbl = None
            if not first_label_done:
                lbl = f"{title_label}"
                first_label_done = True
            elif len(out) % 24 == 0:
                lbl = f"Note {nm1}"

            if polyphonic and len(sorted_notes) >= 2:
                low = sorted_notes[0]
                while low < 48:
                    low += 12
                while low > 76:
                    low -= 12
                nm2 = f"{NOTE_NAMES[low % 12]}{(low // 12) - 1}"
                out.append((f"{nm1}+{nm2}", round(beats, 2), lbl))
            else:
                out.append((nm1, round(beats, 2), lbl))
    return int(round(bpm)), out[:400]

def generate_gcode_text(bpm, notes, end_msg, model, polyphonic=True, theme=None, song_title=""):
    cx, cy = (150, 150) if model == "COREONEL" else (125, 110)
    bs = 60.0 / bpm
    scale = 4.8

    resolved_theme = theme if (theme in SPRITE_LIBRARY) else pick_theme_for_song(song_title or end_msg, bpm, notes)
    sprite = SPRITE_LIBRARY[resolved_theme]

    total_sec = int(round(sum(d * bs for _, d, _ in notes)))
    mins, secs = divmod(max(1, total_sec), 60)

    out = [
        "; generated by PrusaSlicer 2.9.7 on 2026-12-19 at 00:25:00 UTC",
        ";",
        make_qoi_block(16, 16, sprite),
        ";",
        make_qoi_block(160, 120, sprite),
        ";",
        make_qoi_block(313, 173, sprite),
        ";",
        "; external perimeters extrusion width = 0.45mm",
        f"; estimated printing time (normal mode) = {mins}m {secs:02d}s",
        "; filament used [mm] = 0.00",
        "; filament used [g] = 0.00",
        f'M862.3 P "{model}"',
        "M862.5 P2",
        'M862.6 P"Input shaper"',
        "G21", "G90", "G28 X Y",
        f"G1 X{cx} Y{cy} F7200",
        "M204 T9000",
        "G91"
    ]

    px, py = 0.0, 0.0
    dx_dir, dy_dir = 1, 1

    for n, d, l in notes:
        if l:
            clean_l = re.sub(r"[:<>]", "", str(l)).strip()
            if clean_l:
                out.append(f"M117 {clean_l}")
        ms = d * bs * 1000.0
        gap = min(35.0, ms * 0.15)
        play_sec = max(0.03, (ms - gap) / 1000.0)

        if n == "REST":
            out.append(f"G4 P{int(ms)}")
            continue

        parts = n.split("+")
        f1 = name_to_freq(parts[0]) * scale
        f2 = name_to_freq(parts[1]) * scale if (polyphonic and len(parts) > 1) else 0.0

        if f1 <= 0:
            out.append(f"G4 P{int(ms)}")
            continue

        if f2 > 0:
            va = min(f1, 12000.0) * dx_dir
            vb = min(f2, 12000.0) * dy_dir
            vx = 0.5 * (va + vb)
            vy = 0.5 * (va - vb)
            f_cart = math.hypot(vx, vy)
            dist_x = (vx / 60.0) * play_sec
            dist_y = (vy / 60.0) * play_sec
        else:
            f_cart = min(f1, 12000.0)
            if dx_dir == dy_dir:
                dist_x = dx_dir * (f_cart / 60.0) * play_sec
                dist_y = 0.0
            else:
                dist_x = 0.0
                dist_y = dy_dir * (f_cart / 60.0) * play_sec

        if abs(px + dist_x) > 45.0:
            dist_x = -dist_x
            dx_dir *= -1
        if abs(py + dist_y) > 45.0:
            dist_y = -dist_y
            dy_dir *= -1

        px += dist_x
        py += dist_y
        dx_dir *= -1
        if abs(dist_y) > 0:
            dy_dir *= -1

        out.append(f"G1 X{dist_x:.3f} Y{dist_y:.3f} F{int(f_cart)}")
        if gap >= 5:
            out.append(f"G4 P{int(gap)}")

    clean_end = re.sub(r"[:<>]", "", str(end_msg)).strip()
    out += [
        "G90", "M204 T2000",
        f"M117 {clean_end}",
        "; thumbnails = 16x16/QOI, 160x120/QOI, 313x173/QOI",
        "; thumbnails_format = QOI"
    ]
    return "\n".join(out) + "\n"


# --- Hauptfenster ---
class SingingPrinterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Prusa CORE One – The Singing Printer v3.3")
        self.root.geometry("620x645")
        self.root.resizable(False, False)
        self.root.configure(bg="#181a1e")

        self.bg_dark = "#181a1e"
        self.bg_card = "#22252a"
        self.accent = "#fa6831"
        self.fg_light = "#f1f3f5"
        self.fg_muted = "#adb5bd"

        self.out_dir = get_real_desktop_dir()
        self.categorized_songs, self.loaded_pkg_files, self.load_errors = load_all_song_packages()
        self.preview_stop = threading.Event()
        self.is_previewing = False

        self.build_ui()
        self.refresh_library_ui()
        self.root.update_idletasks()
        self.setup_windows_drag_drop()

    def build_ui(self):
        header = tk.Frame(self.root, bg=self.accent, height=52)
        header.pack(fill="x")
        tk.Label(
            header, text="PRUSA CORE ONE – SINGING PRINTER STUDIO",
            bg=self.accent, fg="#ffffff", font=("Segoe UI", 12, "bold")
        ).pack(pady=13)

        main = tk.Frame(self.root, bg=self.bg_dark, padx=18, pady=14)
        main.pack(fill="both", expand=True)

        # Drag & Drop Bereich
        self.drop_frame = tk.Frame(
            main, bg="#252930", highlightbackground=self.accent,
            highlightthickness=2, height=112
        )
        self.drop_frame.pack(fill="x", pady=(0, 12))
        self.drop_frame.pack_propagate(False)

        tk.Label(
            self.drop_frame, text=".MID-DATEI HIER HINEINZIEHEN",
            bg="#252930", fg="#ffffff", font=("Segoe UI", 12, "bold")
        ).pack(pady=(16, 4))

        tk.Label(
            self.drop_frame, text="Erstellt sofort automatisch die fertige .gcode-Datei inkl. Pixel-Art-Cover",
            bg="#252930", fg=self.fg_muted, font=("Segoe UI", 9)
        ).pack()

        tk.Button(
            self.drop_frame, text="Oder MIDI-Datei auswählen...",
            command=self.browse_midi, bg="#343a40", fg="#ffffff",
            relief="flat", padx=12, pady=3, cursor="hand2", font=("Segoe UI", 8)
        ).pack(pady=(8, 0))

        # Einstellungen
        cfg = tk.LabelFrame(main, text=" Einstellungen ", bg=self.bg_card, fg=self.accent, font=("Segoe UI", 9, "bold"), padx=12, pady=8)
        cfg.pack(fill="x", pady=(0, 12))

        self.model_var = tk.StringVar(value="COREONE")
        tk.Radiobutton(cfg, text="Prusa CORE One", variable=self.model_var, value="COREONE", bg=self.bg_card, fg=self.fg_light, selectcolor=self.bg_dark, activebackground=self.bg_card).grid(row=0, column=0, sticky="w", padx=(0, 20))
        tk.Radiobutton(cfg, text="Prusa CORE One L", variable=self.model_var, value="COREONEL", bg=self.bg_card, fg=self.fg_light, selectcolor=self.bg_dark, activebackground=self.bg_card).grid(row=0, column=1, sticky="w")

        self.poly_var = tk.BooleanVar(value=True)
        tk.Checkbutton(cfg, text="Zweistimmigkeit (CoreXY Akkorde)", variable=self.poly_var, bg=self.bg_card, fg=self.fg_light, selectcolor=self.bg_dark, activebackground=self.bg_card).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

        dir_row = tk.Frame(cfg, bg=self.bg_card)
        dir_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        tk.Label(dir_row, text="Speicherort:", bg=self.bg_card, fg=self.fg_light).pack(side="left")
        self.dir_lbl = tk.Label(dir_row, text=self.out_dir, bg=self.bg_card, fg=self.fg_muted, font=("Segoe UI", 8))
        self.dir_lbl.pack(side="left", padx=8)
        tk.Button(dir_row, text="Ändern (z.B. USB-Stick)", command=self.pick_out_dir, bg="#343a40", fg="#ffffff", relief="flat", padx=8, font=("Segoe UI", 8)).pack(side="right")

        # Song-Bibliothek mit Kategorie, Live-Suche & Ordner-Button
        self.quick_frame = tk.LabelFrame(main, text=" Song-Bibliothek ", bg=self.bg_card, fg=self.accent, font=("Segoe UI", 9, "bold"), padx=12, pady=10)
        self.quick_frame.pack(fill="x", pady=(0, 12))

        filter_row = tk.Frame(self.quick_frame, bg=self.bg_card)
        filter_row.pack(fill="x", pady=(0, 8))

        tk.Label(filter_row, text="Kategorie:", bg=self.bg_card, fg=self.fg_light, font=("Segoe UI", 8)).pack(side="left")
        self.cat_combo = ttk.Combobox(filter_row, state="readonly", width=21)
        self.cat_combo.pack(side="left", padx=(6, 12))
        self.cat_combo.bind("<<ComboboxSelected>>", lambda e: self.update_song_list())

        tk.Label(filter_row, text="Suche:", bg=self.bg_card, fg=self.fg_light, font=("Segoe UI", 8)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self.update_song_list())
        search_entry = tk.Entry(filter_row, textvariable=self.search_var, bg="#2b3036", fg="#ffffff", insertbackground="#ffffff", relief="flat", width=18, font=("Segoe UI", 9))
        search_entry.pack(side="left", padx=(6, 0), ipady=2)

        song_row = tk.Frame(self.quick_frame, bg=self.bg_card)
        song_row.pack(fill="x", pady=(0, 8))

        self.song_combo = ttk.Combobox(song_row, state="readonly", width=56)
        self.song_combo.pack(fill="x")

        btn_row = tk.Frame(self.quick_frame, bg=self.bg_card)
        btn_row.pack(fill="x")

        self.preview_btn = tk.Button(
            btn_row, text="Melodie vorhoeren", command=self.toggle_preview,
            bg="#343a40", fg="#ffffff", font=("Segoe UI", 8),
            relief="flat", padx=10, pady=4, cursor="hand2"
        )
        self.preview_btn.pack(side="left", padx=(0, 6))

        tk.Button(
            btn_row, text="Pakete-Ordner waehlen...", command=self.pick_packages_folder,
            bg="#343a40", fg="#ffffff", font=("Segoe UI", 8),
            relief="flat", padx=10, pady=4, cursor="hand2"
        ).pack(side="left")

        tk.Button(
            btn_row, text="Song als G-Code speichern", command=self.export_builtin,
            bg=self.accent, fg="#ffffff", font=("Segoe UI", 9, "bold"),
            relief="flat", padx=12, pady=4, cursor="hand2"
        ).pack(side="right")

        self.status_var = tk.StringVar(value="Bereit!")
        tk.Label(main, textvariable=self.status_var, bg=self.bg_dark, fg="#69db7c", font=("Segoe UI", 9, "bold"), wraplength=580, justify="left").pack(anchor="w")

    def refresh_library_ui(self):
        total_count = len(self.categorized_songs.get("Alle", {}))
        self.quick_frame.config(text=f" Song-Bibliothek ({total_count} Songs verfuegbar) ")
        cats = list(self.categorized_songs.keys())
        self.cat_combo["values"] = cats
        if cats:
            self.cat_combo.current(0)
        self.update_song_list()

        if self.loaded_pkg_files:
            self.status_var.set(f"Geladen: {len(self.loaded_pkg_files)} Pakete ({total_count} Songs) -> {', '.join(self.loaded_pkg_files)}")
        elif self.load_errors:
            self.status_var.set(f"Ladefehler: {self.load_errors[0]}")
        else:
            self.status_var.set("Keine paket_*.py gefunden – klicke auf 'Pakete-Ordner waehlen...'!")

    def pick_packages_folder(self):
        folder = filedialog.askdirectory(title="Ordner waehlen, in dem paket_1..5 liegen")
        if not folder:
            return
        self.categorized_songs, self.loaded_pkg_files, self.load_errors = load_all_song_packages(extra_dirs=[folder])
        self.refresh_library_ui()
        if not self.loaded_pkg_files:
            files_in_dir = [f for f in os.listdir(folder) if f.lower().endswith((".py", ".txt"))]
            messagebox.showwarning(
                "Keine Song-Pakete erkannt",
                f"Im gewaehlten Ordner wurden keine gültigen paket_*.py Dateien gefunden.\n\nGefundene Dateien dort:\n{', '.join(files_in_dir[:10]) or '(keine .py Dateien)'}"
            )

    def update_song_list(self):
        cat = self.cat_combo.get()
        query = self.search_var.get().strip().lower()
        pool = self.categorized_songs.get(cat, {})
        filtered = [k for k in pool.keys() if not query or query in k.lower()]
        self.song_combo["values"] = filtered
        if filtered:
            self.song_combo.current(0)
        else:
            self.song_combo.set("")

    def toggle_preview(self):
        if self.is_previewing:
            self.preview_stop.set()
            return
        if winsound is None:
            messagebox.showinfo("Vorhoeren", "PC-Tonvorschau ist nur unter Windows verfuegbar.")
            return
        key = self.song_combo.get()
        all_songs = self.categorized_songs.get("Alle", {})
        if not key or key not in all_songs:
            return

        _, bpm, _, _, notes = all_songs[key]
        self.preview_stop.clear()
        self.is_previewing = True
        self.preview_btn.config(text="Stopp", bg="#c92a2a")
        self.status_var.set(f"Vorschau laeuft: {key}...")

        def run_audio():
            bs = 60.0 / bpm
            for n, d, _ in notes:
                if self.preview_stop.is_set():
                    break
                ms = max(40, int(d * bs * 1000))
                if n == "REST":
                    self.preview_stop.wait(ms / 1000.0)
                    continue
                top_note = n.split("+")[0]
                freq = int(round(name_to_freq(top_note)))
                if 37 <= freq <= 32767:
                    try:
                        winsound.Beep(freq, max(35, int(ms * 0.85)))
                    except Exception:
                        pass
                gap = max(0.01, (ms * 0.15) / 1000.0)
                self.preview_stop.wait(gap)

            self.root.after(0, self.on_preview_finished)

        threading.Thread(target=run_audio, daemon=True).start()

    def on_preview_finished(self):
        self.is_previewing = False
        self.preview_btn.config(text="Melodie vorhoeren", bg="#343a40")
        self.status_var.set("Bereit!")

    def setup_windows_drag_drop(self):
        try:
            hwnd = self.root.winfo_id()
            top_hwnd = user32.GetParent(hwnd) or hwnd
            shell32.DragAcceptFiles(top_hwnd, True)

            self._old_wndproc = user32.GetWindowLongPtrW(top_hwnd, GWL_WNDPROC)

            def wndproc(h, msg, wparam, lparam):
                if msg == WM_DROPFILES:
                    count = shell32.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)
                    files = []
                    for i in range(count):
                        length = shell32.DragQueryFileW(wparam, i, None, 0) + 1
                        buf = ctypes.create_unicode_buffer(length)
                        shell32.DragQueryFileW(wparam, i, buf, length)
                        files.append(buf.value)
                    shell32.DragFinish(wparam)
                    self.root.after(10, lambda: self.handle_dropped_files(files))
                    return 0
                return user32.CallWindowProcW(self._old_wndproc, h, msg, wparam, lparam)

            self._new_wndproc = WNDPROC(wndproc)
            user32.SetWindowLongPtrW(top_hwnd, GWL_WNDPROC, ctypes.cast(self._new_wndproc, ctypes.c_void_p))
        except Exception as e:
            print("Drag & Drop Warnung:", e)

    def handle_dropped_files(self, files):
        py_files = [f for f in files if f.lower().endswith((".py", ".txt"))]
        if py_files:
            dirs = list({os.path.dirname(os.path.abspath(p)) for p in py_files})
            self.categorized_songs, self.loaded_pkg_files, self.load_errors = load_all_song_packages(extra_dirs=dirs)
            self.refresh_library_ui()
            return

        midis = [f for f in files if f.lower().endswith((".mid", ".midi"))]
        if not midis:
            messagebox.showwarning("Falsches Dateiformat", "Bitte eine .mid-Datei (oder paket_*.py) hineinziehen!")
            return
        for path in midis:
            self.convert_midi_auto(path)

    def browse_midi(self):
        paths = filedialog.askopenfilenames(title="MIDI-Dateien auswählen", filetypes=[("MIDI Dateien", "*.mid *.midi")])
        for path in paths:
            self.convert_midi_auto(path)

    def pick_out_dir(self):
        folder = filedialog.askdirectory(title="Zielordner wählen (z.B. deinen USB-Stick)")
        if folder:
            self.out_dir = folder
            self.dir_lbl.config(text=folder)

    def show_saved_dialog(self, out_path):
        if messagebox.askyesno("G-Code erstellt!", f"Datei gespeichert unter:\n\n{out_path}\n\nOrdner jetzt öffnen?"):
            os.startfile(os.path.dirname(out_path))

    def convert_midi_auto(self, midi_path):
        try:
            model = self.model_var.get()
            poly = self.poly_var.get()

            bpm, notes = midi_to_notes(midi_path, polyphonic=poly)
            base_title = os.path.splitext(os.path.basename(midi_path))[0]
            theme = pick_theme_for_song(base_title, bpm, notes)
            gcode = generate_gcode_text(
                bpm, notes, base_title.upper()[:18], model,
                polyphonic=poly, theme=theme, song_title=base_title
            )

            safe_name = f"{model}_{re.sub(r'[^A-Za-z0-9]+', '_', base_title)}.gcode"
            out_path = os.path.join(self.out_dir, safe_name)

            with open(out_path, "w", encoding="utf-8") as f:
                f.write(gcode)

            self.status_var.set(f"Fertig ({theme}): {safe_name}")
            self.show_saved_dialog(out_path)
        except Exception as e:
            self.status_var.set("Fehler beim Konvertieren.")
            messagebox.showerror("Fehler", f"Konnte MIDI nicht lesen:\n{e}")

    def export_builtin(self):
        key = self.song_combo.get()
        all_songs = self.categorized_songs.get("Alle", {})
        if not key or key not in all_songs:
            messagebox.showwarning("Kein Song", "Bitte waehle zuerst einen Song aus der Liste!")
            return
        title, bpm, end_msg, theme, notes = all_songs[key]
        model = self.model_var.get()
        gcode = generate_gcode_text(
            bpm, notes, end_msg, model,
            polyphonic=self.poly_var.get(),
            theme=theme, song_title=title
        )

        safe_name = f"{model}_{title}.gcode"
        out_path = os.path.join(self.out_dir, safe_name)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(gcode)

        self.status_var.set(f"Fertig ({theme}): {safe_name}")
        self.show_saved_dialog(out_path)

if __name__ == "__main__":
    root = tk.Tk()
    app = SingingPrinterApp(root)
    root.mainloop()
