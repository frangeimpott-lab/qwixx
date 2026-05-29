#!/usr/bin/env python3
"""Qwixx – Terminalspiel für 2 Spieler"""

import random
import os
import re
import sys
import time

_ANSI_RE = re.compile(r'\033\[[0-9;]*m')

def _vlen(s):
    return len(_ANSI_RE.sub('', s))

def _pad(s, width):
    return s + ' ' * max(0, width - _vlen(s))

R  = '\033[91m'   # Rot
Y  = '\033[93m'   # Gelb
G  = '\033[92m'   # Grün
B  = '\033[94m'   # Blau
BO = '\033[1m'    # Fett
RS = '\033[0m'    # Reset
DM = '\033[2m'    # Gedimmt

VERSION = "0.13"

_DIE_PIPS = {
    1: ["     ", "  ●  ", "     "],
    2: ["    ●", "     ", "●    "],
    3: ["    ●", "  ●  ", "●    "],
    4: ["●   ●", "     ", "●   ●"],
    5: ["●   ●", "  ●  ", "●   ●"],
    6: ["●   ●", "●   ●", "●   ●"],
}

COLORS = ['rot', 'gelb', 'grün', 'blau']
COLOR_ALIAS = {
    'r': 'rot',  'rot':  'rot',
    'g': 'gelb', 'ge':   'gelb', 'gelb': 'gelb',
    'gr': 'grün','grün': 'grün', 'grun': 'grün',
    'b': 'blau', 'bl':   'blau', 'blau': 'blau',
}
ANSI = {'rot': R, 'gelb': Y, 'grün': G, 'blau': B}
ROWS = {
    'rot':  list(range(2, 13)),
    'gelb': list(range(2, 13)),
    'grün': list(range(12, 1, -1)),
    'blau': list(range(12, 1, -1)),
}

_MATH_ERRORS = [
    lambda w1, w2, n: f"Ähm... {w1} + {w2} = {n}? Dein Mathelehrer weint gerade.",
    lambda w1, w2, n: f"Sehr kreativ, aber leider falsch. {w1} + {w2} ist kein {n}.",
    lambda w1, w2, n: f"Taschenrechner zu Hause gelassen? {n} ist nicht die Antwort.",
    lambda w1, w2, n: f"Interessante Interpretation von Addition, aber nein.",
    lambda w1, w2, n: f"NASA würde diesen Rechenfehler nicht tolerieren.",
    lambda w1, w2, n: f"{n}? Mutig. Falsch, aber mutig.",
    lambda w1, w2, n: f"Albert Einstein rotiert gerade im Grab. Nicht {n}!",
]


def fmt_time(seconds):
    s = int(seconds)
    return f"{s // 60:02d}:{s % 60:02d}"


def _parse_color(s):
    return COLOR_ALIAS.get(s.strip().lower())

def _parse_input(raw):
    raw = raw.strip().lower()
    parts = raw.split()
    if len(parts) == 2:
        color = _parse_color(parts[0])
        try:
            return (color, int(parts[1])) if color else None
        except ValueError:
            return None
    if len(parts) == 1:
        s = parts[0]
        for prefix_len in (2, 1):
            color = _parse_color(s[:prefix_len])
            rest  = s[prefix_len:]
            if color and rest.isdigit() and rest:
                return (color, int(rest))
    return None


class Scorecard:
    def __init__(self):
        self.crossed   = {c: [] for c in COLORS}
        self.locked    = {c: False for c in COLORS}
        self.penalties = 0

    def can_cross(self, color, number):
        if self.locked[color]:
            return False
        row = ROWS[color]
        if number not in row:
            return False
        idx      = row.index(number)
        last_idx = max((row.index(n) for n in self.crossed[color]), default=-1)
        if idx <= last_idx:
            return False
        if idx == len(row) - 1 and len(self.crossed[color]) < 5:
            return False
        return True

    def cross(self, color, number):
        self.crossed[color].append(number)
        if number == ROWS[color][-1]:
            self.locked[color] = True
            return True
        return False

    def count_crosses(self, color):
        n = len(self.crossed[color])
        if ROWS[color][-1] in self.crossed[color]:
            n += 1
        return n

    def row_score(self, color):
        n = self.count_crosses(color)
        return n * (n + 1) // 2

    def total_score(self):
        return sum(self.row_score(c) for c in COLORS) - self.penalties * 5


class Dice:
    def __init__(self):
        self.w1  = 0
        self.w2  = 0
        self.col = {c: 0 for c in COLORS}

    def roll(self):
        self.w1 = random.randint(1, 6)
        self.w2 = random.randint(1, 6)
        for c in COLORS:
            self.col[c] = random.randint(1, 6)

    @property
    def white_sum(self):
        return self.w1 + self.w2

    def color_options(self, color):
        return sorted(set([self.w1 + self.col[color], self.w2 + self.col[color]]))


class Player:
    def __init__(self, name):
        self.name = name
        self.sc   = Scorecard()


# ─── Darstellung ─────────────────────────────────────────────────────────────

def clear():
    os.system('clear' if os.name == 'posix' else 'cls')


def fmt_row(sc, color):
    row   = ROWS[color]
    ansi  = ANSI[color]
    parts = []
    for n in row:
        if n in sc.crossed[color]:
            parts.append(f"{ansi}{BO}[{n:2d}]{RS}")
        else:
            parts.append(f"{DM} {n:2d} {RS}")
    lock_sym = f"{ansi}{BO}[LOCK]{RS}" if sc.locked[color] else f"{DM}      {RS}"
    n_x  = sc.count_crosses(color)
    pts  = sc.row_score(color)
    return f"  {ansi}{BO}{color.upper():5}{RS} {' '.join(parts)} {lock_sym}  {n_x}x = {pts:2d}P"


def show_board(players, round_num=None, subtitle="", show_only=None):
    clear()
    width = 76
    print(f"\n{BO}{'Q W I X X  v' + VERSION:^{width}}{RS}")
    info = (f"Runde {round_num}  " if round_num else "") + subtitle
    print(f"{info:^{width}}\n" + "─" * width)
    for p in ([show_only] if show_only else players):
        sc = p.sc
        pen = "X" * sc.penalties + "o" * (4 - sc.penalties)
        print(f"\n  {BO}{p.name}{RS}   Fehlwürfe: [{pen}]   Punkte: {BO}{sc.total_score()}{RS}")
        for c in COLORS:
            print(fmt_row(sc, c))
    print("\n" + "─" * width + "\n")


def _die_art(value, color=""):
    p = _DIE_PIPS[value]
    c = color + BO
    return [
        f"{c}┌─────┐{RS}",
        f"{c}│{p[0]}│{RS}",
        f"{c}│{p[1]}│{RS}",
        f"{c}│{p[2]}│{RS}",
        f"{c}└─────┘{RS}",
    ]


def _vcenter(s, width):
    pad = max(0, width - _vlen(s))
    return ' ' * (pad // 2) + s + ' ' * (pad - pad // 2)


def show_dice(dice):
    gap = "   "

    def render(pairs, labels):
        arts = [_die_art(v, c) for v, c in pairs]
        print("  " + gap.join(_vcenter(l, 7) for l in labels))
        for lines in zip(*arts):
            print("  " + gap.join(lines))
        print()

    render([(dice.w1, ""), (dice.w2, "")], ["Weiß 1", "Weiß 2"])
    render(
        [(dice.col['rot'],  R), (dice.col['gelb'], Y),
         (dice.col['grün'], G), (dice.col['blau'], B)],
        [f"{R}Rot{RS}", f"{Y}Gelb{RS}", f"{G}Grün{RS}", f"{B}Blau{RS}"]
    )


# ─── Übergabe-Screens ────────────────────────────────────────────────────────

def wait_for_space(prompt):
    print(prompt)
    if sys.platform == 'win32':
        import msvcrt
        while msvcrt.getch() != b' ':
            pass
    else:
        import tty, termios
        fd  = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while sys.stdin.read(1) != ' ':
                pass
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
    print()


def handoff(name, action, dice, round_num):
    """Zeigt Würfelergebnis und wartet bis der genannte Spieler bestätigt."""
    clear()
    width = 76
    print(f"\n{BO}{'Q W I X X  v' + VERSION:^{width}}{RS}")
    print(f"{'Runde ' + str(round_num) + '  –  Würfelergebnis':^{width}}\n" + "─" * width + "\n")
    show_dice(dice)
    input(f"  {name}, drücke Enter {action} →")


# ─── Eingaben ────────────────────────────────────────────────────────────────

def ask_white_move(player, dice):
    ws    = dice.white_sum
    avail = [c for c in COLORS if player.sc.can_cross(c, ws)]
    print(f"  {BO}{player.name}{RS} — Weißwürfe (Weiß 1 + Weiß 2)")
    if not avail:
        print("  Kein gültiger Zug mit der Weißsumme möglich.")
        input("  [Enter] →")
        return None
    print("  Eingabe: farbe+zahl  oder Enter zum Überspringen  (r/g/gr/b)")
    while True:
        raw = input("  > ").strip().lower()
        if raw in ('nein', 'n', ''):
            return None
        parsed = _parse_input(raw)
        if parsed is None:
            print("  Ungültig. Beispiel: 'r7' oder 'r 7'")
            continue
        c, n = parsed
        if n != ws:
            print(f"  {random.choice(_MATH_ERRORS)(dice.w1, dice.w2, n)}")
            continue
        if c not in avail:
            print(f"  {ANSI[c]}{c}{RS} ist für diese Summe nicht ankreuzbar.")
            continue
        return (c, n)


def ask_color_move(player, dice):
    avail = []
    for c in COLORS:
        for n in dice.color_options(c):
            if player.sc.can_cross(c, n):
                avail.append((c, n))
    print(f"  {BO}{player.name}{RS} — Farbwurf (Weiß 1 oder Weiß 2 + Farbe, nur aktiver Spieler):")
    if not avail:
        print("  Keine gültigen Farboptionen verfügbar.")
        input("  [Enter] →")
        return None
    print("  Eingabe: farbe+zahl  oder Enter zum Überspringen  (r/g/gr/b)")
    while True:
        raw = input("  > ").strip().lower()
        if raw in ('nein', 'n', ''):
            return None
        parsed = _parse_input(raw)
        if parsed and parsed in avail:
            return parsed
        print("  Ungültig. Beispiel: 'r7' oder 'r 7'")


# ─── Spiellogik ──────────────────────────────────────────────────────────────

def apply_cross(players, player, color, number):
    locked = player.sc.cross(color, number)
    if locked:
        for p in players:
            p.sc.locked[color] = True
    return locked


def play_turn(players, active_idx, dice, round_num, times):
    active      = players[active_idx]
    inactive    = players[1 - active_idx]
    active_i    = active_idx
    inactive_i  = 1 - active_idx

    # ── Würfeln per Leertaste ──
    clear()
    width = 76
    print(f"\n{BO}{'Q W I X X  v' + VERSION:^{width}}{RS}")
    print(f"{'Runde ' + str(round_num) + '  –  Am Zug: ' + active.name:^{width}}\n" + "─" * width)
    if any(t > 0 for t in times):
        print(f"\n  ⏱  {players[0].name}: {fmt_time(times[0])}   {players[1].name}: {fmt_time(times[1])}")
    wait_for_space(f"\n  {active.name}, drücke Leertaste zum Würfeln …")
    dice.roll()

    # ── Phase 1: Weißwurf – inaktiver Spieler ──
    handoff(inactive.name, "um dein Kreuz zu setzen (Weißwurf)", dice, round_num)
    show_board(players, round_num, "PHASE 1 – Weißwürfe", show_only=inactive)
    show_dice(dice)
    t0 = time.time()
    move = ask_white_move(inactive, dice)
    times[inactive_i] += time.time() - t0
    if move:
        c, n = move
        locked = apply_cross(players, inactive, c, n)
        print(f"  ✓ {inactive.name} kreuzt {n} in {ANSI[c]}{c}{RS} an." +
              (f"  → {ANSI[c]}{BO}{c.upper()} GESPERRT!{RS}" if locked else ""))
        input("  [Enter] →")

    # ── Phase 1: Weißwurf – aktiver Spieler ──
    handoff(active.name, "um dein Kreuz zu setzen (Weißwurf)", dice, round_num)
    show_board(players, round_num, "PHASE 1 – Weißwürfe", show_only=active)
    show_dice(dice)
    t0 = time.time()
    white_move = ask_white_move(active, dice)
    times[active_i] += time.time() - t0
    if white_move:
        c, n = white_move
        locked = apply_cross(players, active, c, n)
        print(f"  ✓ {active.name} kreuzt {n} in {ANSI[c]}{c}{RS} an." +
              (f"  → {ANSI[c]}{BO}{c.upper()} GESPERRT!{RS}" if locked else ""))
        input("  [Enter] →")

    # ── Phase 2: Farbwurf – aktiver Spieler ──
    handoff(active.name, "für deinen Farbwurf", dice, round_num)
    show_board(players, round_num, "PHASE 2 – Farbwurf", show_only=active)
    show_dice(dice)
    t0 = time.time()
    color_move = ask_color_move(active, dice)
    times[active_i] += time.time() - t0
    if color_move:
        c, n = color_move
        locked = apply_cross(players, active, c, n)
        print(f"  ✓ {active.name} kreuzt {n} in {ANSI[c]}{c}{RS} an." +
              (f"  → {ANSI[c]}{BO}{c.upper()} GESPERRT!{RS}" if locked else ""))
        input("  [Enter] →")

    # ── Fehlwurf prüfen ──
    if white_move is None and color_move is None:
        active.sc.penalties += 1
        print(f"\n  X {active.name} hat nichts angekreuzt → Fehlwurf! ({active.sc.penalties}/4)")
        input("  [Enter] →")


def game_over(players):
    locked = sum(1 for c in COLORS if any(p.sc.locked[c] for p in players))
    return locked >= 2 or any(p.sc.penalties >= 4 for p in players)


def show_results(players, times):
    clear()
    width = 60
    print(f"\n{BO}{'S P I E L E N D E':^{width}}{RS}\n" + "═" * width)
    results = []
    for i, p in enumerate(players):
        sc    = p.sc
        total = sc.total_score()
        results.append((total, p.name))
        print(f"\n  {BO}{p.name}{RS}   ⏱ {fmt_time(times[i])}")
        for c in COLORS:
            n = sc.count_crosses(c)
            print(f"    {ANSI[c]}{c.upper():5}{RS}  {n:2d} Kreuze  = {sc.row_score(c):3d} Punkte")
        print(f"    Fehlwürfe  {sc.penalties} x (-5) = {-sc.penalties * 5:4d} Punkte")
        print(f"    {BO}Gesamt: {total} Punkte{RS}")
    results.sort(reverse=True)
    print(f"\n{'═' * width}")
    if results[0][0] == results[1][0]:
        print(f"\n  {BO}Unentschieden! Beide: {results[0][0]} Punkte{RS}\n")
    else:
        print(f"\n  {BO}Gewinner: {results[0][1]} mit {results[0][0]} Punkten!{RS}\n")


# ─── Start ───────────────────────────────────────────────────────────────────

def main():
    clear()
    print(f"\n{BO}{'Q W I X X  v' + VERSION:^60}{RS}")
    print(f"{'Würfelspiel · 2 Spieler':^60}\n")
    name1 = input("  Name Spieler 1: ").strip() or "Spieler 1"
    name2 = input("  Name Spieler 2: ").strip() or "Spieler 2"

    players    = [Player(name1), Player(name2)]
    dice       = Dice()
    times      = [0.0, 0.0]
    active_idx = 0
    round_num  = 1

    while not game_over(players):
        play_turn(players, active_idx, dice, round_num, times)
        active_idx = 1 - active_idx
        if active_idx == 0:
            round_num += 1

    show_results(players, times)
    input("  [Enter] zum Beenden")


if __name__ == '__main__':
    main()
