"""Fewest moves for 4 by 4 sliding puzzles: an exact, layered A* search.

The bound adds up exact pattern distances of three groups of five tiles, each with the
blank tracked, read twice: on the board and on its mirror image. tools/make_tables.py
works the tables out and says how tables.txt is laid out. A move changes each reading by
exactly one, up or down, so the parity of the excess over the plain steps is all we keep.
"""
import gc
import os


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, 'tables.txt'), 'rb') as f:
        text = f.read()
    groups = (1, 2, 3, 6, 7), (13, 5, 9, 10, 14), (4, 8, 11, 12, 15)  # inner tile first
    cells = range(16)
    flip = [c % 4 * 4 + c // 4 for c in cells]  # the cell a cell is mirrored to
    part = {t: (g, k) for g, group in enumerate(groups) for k, t in enumerate(group)}

    # Numbers 0 to 119 are written as the characters 1 to 127 that end no line.
    back = bytes([0, *range(9)]) + bytes(4) + bytes(range(9, 23)) + bytes(3) + bytes(range(23, 120)) + bytes(128)
    places = text[:393216].translate(back)
    high, low = places[:196608], places[196608:]
    at = 393216
    rows = []
    first = []  # number of the first block of each group's rows
    for blocks in (90, 72, 74):
        first.append((at - 393216) // 120)
        rows.append([[text[i:i + 120] for i in range(a, a + blocks * 120, 120)]
                     for a in range(at, at + blocks * 1920, blocks * 120)])
        at += blocks * 1920
    least = at
    at = len(text) - 4096
    parity = [text[i:i + 128] for i in range(at, at + 4096, 128)]

    # turns[w]: the moves open to a blank on cell w % 16 that came from side w // 16
    def slot(tile, z, q):
        g, k = part[tile]
        return (g, 0, rows[g][z]) if k == 0 else (g, z - q << 4 * k - 4, None)

    near = [[q for q in (z - 4, z - 1, z + 1, z + 4)
             if 0 <= q < 16 and (q % 4 == z % 4 or q // 4 == z // 4)] for z in cells]
    names = [(z, p) for z in sorted(cells, key=lambda z: (z // 4 + z % 4) % 2) for p in near[z] + [16]]
    number = {name: w for w, name in enumerate(names)}
    dark = sum((z // 4 + z % 4) % 2 == 0 for z, p in names)
    step = {}
    for z in cells:
        for q in near[z]:
            moves = [None]
            for t in range(1, 16):
                home = t - 1
                if z // 4 == q // 4:
                    away = abs(home % 4 - z % 4) > abs(home % 4 - q % 4)
                else:
                    away = abs(home // 4 - z // 4) > abs(home // 4 - q // 4)
                g, d, r = slot(t, z, q)
                h, e, s = slot(flip[home] + 1, flip[z], flip[q])
                moves.append((g, d, r, parity[16 * away + q], h + 3, e, s, parity[16 * away + flip[q]], away))
            step[z, q] = q, number[q, z], moves
    turns = [[step[z, q] for q in near[z] if q != p] for z, p in names]
    swap = [bytes([t if c == 0 else 0 if c == t else c for c in range(256)]) for t in cells]
    goal = bytes([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0])

    folder = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    name = next(n for n in os.listdir(folder) if n.endswith('.in'))
    with open(os.path.join(folder, name), 'rb') as f:
        numbers = bytes(map(int, f.read().split()))
    answers = []
    for start in range(0, len(numbers), 16):
        board = numbers[start:start + 16]
        z = board.index(0)
        slots = []
        loose = 0  # how far the first reading lies below the second, in steps of two moves
        for mirrored in (0, 1):
            for g, group in enumerate(groups):
                if mirrored:
                    where = [flip[board.index(flip[t - 1] + 1)] for t in group]
                else:
                    where = [board.index(t) for t in group]
                n = 65536 * g + where[1] + 16 * where[2] + 256 * where[3] + 4096 * where[4]
                r = rows[g][where[0]]
                odd = parity[flip[z] if mirrored else z][r[high[n]][low[n]]]
                b = first[g] + where[0] * len(r) + high[n]
                excess = text[least + b // 3 * 120 + low[n]] - 32 >> 2 * (b % 3) & 3
                if (excess ^ odd) & 1:
                    excess += 1
                loose += excess if mirrored else -excess
                slots.append((n, r, odd))
        # A node: moves made, board, blank and where it came from, loose, the six pattern places.
        stack = [(0, board, number[z, 16], loose, slots)]
        later = [[] for _ in range(99)]
        seen = set()
        ripe = []
        while True:
            if stack:
                node = stack.pop()
            elif ripe:  # a move that rose above the last layer fits this one, whatever it did
                (made, board, w, loose, slots), (q, w2, moves) = ripe.pop()
                t = board[q]
                g, d, r, odds, h, e, s, evens, away = moves[t]
                n, a, c = slots[g]
                m, b, f = slots[h]
                n += d
                m += e
                a = r or a
                b = s or b
                x = odds[a[high[n]][low[n]]]
                y = evens[b[high[m]][low[m]]]
                slots = slots[:]
                slots[g] = n, a, x ^ away
                slots[h] = m, b, y ^ away
                node = made + 1, board.translate(swap[t]), w2, loose + (x == c) - (y == f), slots
            else:  # next layer, two moves longer, the nodes nearest home first
                ripe = [entry for entries in later for entry in entries]
                later = [[] for _ in range(99)]
                continue
            made, board, w, loose, slots = node
            if w < dark:
                if board in seen:
                    continue
                seen.add(board)
                if board == goal:
                    break
            for turn in turns[w]:
                q, w2, moves = turn
                t = board[q]
                g, d, r, odds, h, e, s, evens, away = moves[t]
                n, a, c = slots[g]
                n += d
                if r:
                    a = r
                x = odds[a[high[n]][low[n]]]
                if x == c or loose > 0:
                    m, b, f = slots[h]
                    m += e
                    if s:
                        b = s
                    y = evens[b[high[m]][low[m]]]
                    if y == f or loose < 0:
                        fresh = slots[:]
                        fresh[g] = n, a, x ^ away
                        fresh[h] = m, b, y ^ away
                        stack.append((made + 1, board.translate(swap[t]), w2, loose + (x == c) - (y == f), fresh))
                        continue
                later[made].append((node, turn))
        answers.append(made)

    folder = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    with open(os.path.join(folder, name[:-3] + '.out'), 'wb') as f:
        f.write(''.join(f'{n}\n' for n in answers).encode())


gc.disable()  # nothing here is a cycle, and the run is short
main()
os._exit(0)  # the answers are written and closed; do not tidy up memory object by object
