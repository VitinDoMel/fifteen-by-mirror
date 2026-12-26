"""Fewest moves for 4 by 4 sliding puzzles: an exact, layered A* search.

The bound adds up exact pattern distances of three groups of five tiles, each with the
blank tracked, read twice: on the board and on its mirror image. tools/make_tables.py
works the tables out and says how tables.txt is laid out. A move changes each reading by
exactly one, up or down, so the parity of the excess over the plain steps is all we keep.
"""
import gc
import os


def main():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.txt'), 'rb') as f:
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
    # parity[q][kind], and 16 further on, flipped
    parity = [tuple([c & 1 for c in text[i:i + 128]]) for i in range(at, at + 4096, 128)]

    near = [[q for q in (z - 4, z - 1, z + 1, z + 4)
             if 0 <= q < 16 and (q % 4 == z % 4 or q // 4 == z // 4)] for z in cells]
    # Boards are 16 tiles and a mark, which is 16 on a board no way may lead to, else 17.
    swap = [bytes([t if c == 0 else 0 if c == t else c + (c == 16) for c in range(256)]) for t in cells]
    swaps = [[one.translate(two) for two in swap] for one in swap]  # two moves in one

    # turns[w]: the ways on for the blank, w = 80 * (is the mirror the tight reading) + 5 * cell
    # + side it came from. The tight reading is the larger one, and is looked at first.
    # From 160 + cell and 176 + cell the only way is to that cell, from the first one near it.
    def slot(tile, z, q):
        g, k = part[tile]
        return (g, 0, rows[g][z]) if k == 0 else (g, z - q << 4 * k - 4, None)

    turns = [[] for _ in range(192)]
    for z in cells:
        for i, q in enumerate(near[z]):
            side = 5 * q + near[q].index(z)
            plain, mirror = [None], [None]
            for home in range(15):
                if z // 4 == q // 4:
                    away = abs(home % 4 - z % 4) > abs(home % 4 - q % 4)
                else:
                    away = abs(home // 4 - z // 4) > abs(home // 4 - q // 4)
                g, d, r = slot(home + 1, z, q)
                h, e, s = slot(flip[home] + 1, flip[z], flip[q])
                one = g, d, r, parity[16 * away + q]
                two = h + 3, e, s, parity[16 * away + flip[q]]
                plain.append((*one, *two, away, side, swaps[home + 1]))
                mirror.append((*two, *one, away, side + 80, swaps[home + 1]))
            for p in range(5):
                if p != i:
                    turns[5 * z + p].append((q, plain))
                    turns[5 * z + p + 80].append((q, mirror))
            if near[q][0] == z:
                turns[160 + q].append((q, plain))
                turns[176 + q].append((q, mirror))

    folder = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    name = next(n for n in os.listdir(folder) if n.endswith('.in'))
    with open(os.path.join(folder, name), 'rb') as f:
        given = bytes(map(int, f.read().split()))
    goal = bytes([*range(1, 16), 0, 17])
    answers = []
    for start in range(0, len(given), 16):
        # The search goes two moves at a time, so its boards all have the blank on a dark
        # cell, as the goal has. From a light one it starts a move early, with one way on.
        board = given[start:start + 16] + b'\x11'
        z = board.index(0)
        made = 0
        w = 5 * z + 4
        if (z // 4 + z % 4) % 2:
            made = -1
            w = 160 + z
            z = near[z][0]
            board = board[:16].translate(swap[board[z]]) + b'\x10'
        # A node: for each of the six patterns the place of its outer tiles, the rows of its
        # inner one and the parity of its excess, then moves made, board, w and slack. The slack
        # is how far the looser reading lies below the tight one, in steps of two moves.
        node = []
        slack = 0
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
                slack += excess if mirrored else -excess
                node.append((n, r, odd))
        if slack > 0:
            w += 80 if w < 80 else 16
        stack = [node + [made, board, w, abs(slack)]]
        wait = []
        if made:  # the way back to where it started early is two moves longer: next layer
            w = 5 * z + near[z].index(w % 16) + 80 * (slack > 0)
            wait = [node + [1, board[:16] + b'\x11', w, abs(slack)]]
        later = [[] for _ in range(99)]
        seen = {goal}
        ripe = []
        while True:
            if stack:
                node = stack.pop()
                board = node[7]
                if board in seen:
                    if board == goal:
                        break
                    continue
                seen.add(board)
                made = node[6]
                later[made].append(node)
                made += 2
                left = node[9]
                for q, moves in turns[node[8]]:
                    g, d, r, odds, h, e, s, evens, away, w, change = moves[board[q]]
                    was = n, a, c = node[g]
                    n += d
                    if r:
                        a = r
                    if odds[a[high[n]][low[n]]] == c:
                        too = m, b, f = node[h]
                        m += e
                        if s:
                            b = s
                        slack = left
                        y = evens[b[high[m]][low[m]]]
                        if y != f:
                            if not slack:
                                continue
                            slack -= 1
                        node[g] = n, a, c ^ away  # until its ways on are done
                        node[h] = m, b, y ^ away
                        for q, moves in turns[w]:
                            t = board[q]
                            i, d, r, odds, j, e, s, evens, away, w, _ = moves[t]
                            n, a, c = node[i]
                            n += d
                            if r:
                                a = r
                            if odds[a[high[n]][low[n]]] == c:
                                m, b, f = node[j]
                                m += e
                                if s:
                                    b = s
                                y = evens[b[high[m]][low[m]]]
                                if y == f:
                                    fresh = node[:]
                                    fresh[9] = slack
                                elif slack:
                                    fresh = node[:]
                                    fresh[9] = slack - 1
                                else:
                                    continue
                                fresh[i] = n, a, c ^ away
                                fresh[j] = m, b, y ^ away
                                fresh[6] = made
                                fresh[7] = board.translate(change[t])
                                fresh[8] = w
                                stack.append(fresh)
                        node[g] = was
                        node[h] = too
            elif ripe:  # pairs of moves too long for the last layer that fit this one
                node = ripe.pop()
                board = node[7]
                more = len(node) - 9  # layers since it was opened
                again = False
                for q, moves in turns[node[8]]:
                    g, d, r, odds, h, e, s, evens, away, w, change = moves[board[q]]
                    was = n, a, c = node[g]
                    too = m, b, f = node[h]
                    n += d
                    m += e
                    a = r or a
                    b = s or b
                    x = odds[a[high[n]][low[n]]]
                    y = evens[b[high[m]][low[m]]]
                    node[g] = n, a, x ^ away
                    node[h] = m, b, y ^ away
                    one = more - (x != c)  # how often each reading may still rise
                    two = more - (y != f) + node[9]
                    for q, moves in turns[w]:
                        t = board[q]
                        i, d, r, odds, j, e, s, evens, away, w, _ = moves[t]
                        n, a, c = node[i]
                        m, b, f = node[j]
                        n += d
                        m += e
                        a = r or a
                        b = s or b
                        x = odds[a[high[n]][low[n]]]
                        y = evens[b[high[m]][low[m]]]
                        tight = one - (x != c)
                        loose = two - (y != f)
                        if tight < 0 or loose < 0:
                            again = True
                        elif not tight or not loose:  # else it was done before
                            fresh = node[:10]
                            fresh[i] = n, a, x ^ away
                            fresh[j] = m, b, y ^ away
                            fresh[6] += 2
                            fresh[7] = board.translate(change[t])
                            if tight:  # the other reading is the tight one now
                                w += 80 if w < 80 else -80
                            fresh[8] = w
                            fresh[9] = tight or loose
                            stack.append(fresh)
                    node[g] = was
                    node[h] = too
                if again:
                    later[node[6]].append(node + [None])
            else:  # next layer, two moves longer, the nodes nearest home first
                ripe = [node for nodes in later for node in nodes]
                later = [[] for _ in range(99)]
                stack = wait
                wait = []
        answers.append(node[6])

    folder = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    with open(os.path.join(folder, name[:-3] + '.out'), 'wb') as f:
        f.write(''.join(f'{n}\n' for n in answers).encode())


gc.disable()  # nothing here is a cycle, and the run is short
main()
os._exit(0)  # the answers are written and closed; do not tidy up memory object by object
