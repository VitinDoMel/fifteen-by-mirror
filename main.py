"""Fewest moves for 4 by 4 sliding puzzles: an exact, layered A* search.

The bound adds up exact pattern distances of three groups of five tiles, each with the
blank tracked, read twice: on the board and on its mirror image. tools/make_tables.py
works the tables out and says how tables.txt is laid out. A move changes each reading by
exactly one, up or down, so the parity of the excess over the plain steps is all we keep.
"""
import gc
import os

# The place of a pattern: 4 bits each for the cells of its tiles, then the group. With an odd
# excess it is counted from the end of the list of places, that is below 0.
ODD = -1 << 22
HIGH = 3 << 20  # where the parts of the tables are in that list
LOW = HIGH + 196608
ROWS = LOW + 196608
LEAST = ROWS + 483328
KINDS = LEAST + 120832


def main():
    # The kind of each pattern by its place, 0 while not known, and behind the three groups
    # the text of the tables.
    kinds = bytearray(-ODD)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.txt'), 'rb', 0) as f:
        at = HIGH
        while size := f.readinto(memoryview(kinds)[at:]):
            at += size
    groups = (1, 2, 3, 6, 7), (13, 5, 9, 10, 14), (4, 8, 11, 12, 15)  # inner tile first
    cells = range(16)
    flip = [c % 4 * 4 + c // 4 for c in cells]  # the cell a cell is mirrored to
    part = {t: (g, k) for g, group in enumerate(groups) for k, t in enumerate(group)}

    # odd[q][kind]: is the excess odd with the blank on q
    odd = [tuple([c == 51 for c in kinds[i:i + 128]]) for i in range(KINDS, KINDS + 2048, 128)]
    # Where the blocks of rows are, by group and character: numbers from 0 are written as the
    # characters from 1 that end no line.
    marks = [*range(1, 10), *range(14, 28), *range(31, 98)]
    blocks = [dict(zip(marks, range(ROWS + 2048 * n, LEAST, 2048))) for n in (0, 90, 162)]

    # Rows are copied to their places when first asked for: a search sees about one in eight.
    def fill(k, kinds=kinds, blocks=blocks):  # given here to stay plain locals of main
        k &= -ODD - 1
        n = k >> 4
        i = blocks[n >> 16][kinds[HIGH + n]] + 16 * kinds[LOW + n]
        n *= 16
        kinds[n:n + 16] = kinds[i:i + 16]
        return kinds[k]

    near = [[q for q in (z - 4, z - 1, z + 1, z + 4)
             if 0 <= q < 16 and (q % 4 == z % 4 or q // 4 == z // 4)] for z in cells]
    # Boards are 16 tiles and a mark, which is 16 on a board no way may lead to, else 17.
    swap = [bytes.maketrans(bytes([0, t, 16]), bytes([t, 0, 17])) for t in cells]
    swaps = [[one.translate(two) for two in swap] for one in swap]  # two moves in one

    # turns[w]: the ways on for the blank, w = 80 * (is the mirror the tight reading) + 5 * cell
    # + side it came from. The tight reading is the larger one, and is looked at first.
    # From 160 + cell and 176 + cell the only way is to that cell, from the first one near it.
    turns = [[] for _ in range(192)]
    tiles = [(*part[t], *part[flip[t - 1] + 1], (t - 1) % 4, (t - 1) // 4, swaps[t]) for t in range(1, 16)]
    for z in cells:
        for i, q in enumerate(near[z]):
            side = 5 * q + near[q].index(z)
            ways = turns[side], turns[side + 80]  # from there on, and with the other reading tight
            tight, other = odd[q], odd[flip[q]]
            plain, mirror = [None], [None]
            one = z ^ q
            two = flip[z] ^ flip[q]
            across = z // 4 == q // 4
            line = q % 4 if across else q // 4  # a tile from here goes away if its home is
            for g, k, h, m, x, y, change in tiles:  # on this line or on the far side of it
                home = x if across else y
                away = ODD if (home >= line if q > z else home <= line) else 0
                d = one << 4 * k | away
                e = two << 4 * m | away
                h += 3
                plain.append((g, d, tight, (h, e, other, *ways, change)))
                mirror.append((h, e, other, (g, d, tight, *ways[::-1], change)))
            for p in range(5):
                if p != i:
                    turns[5 * z + p].append((q, plain))
                    turns[5 * z + p + 80].append((q, mirror))
            if near[q][0] == z:
                turns[160 + q].append((q, plain))
                turns[176 + q].append((q, mirror))

    folder = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    name = next(n for n in os.listdir(folder) if n.endswith('.in'))
    with open(os.path.join(folder, name), 'rb', 0) as f:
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
        # A node: the six places, moves made, board, ways on, slack. The slack is how far the
        # looser reading lies below the tight one, in steps of two moves.
        node = []
        slack = 0
        for mirrored in (0, 1):
            for g, group in enumerate(groups):
                k = g << 20
                for i, t in enumerate(group):
                    k |= (flip[board.index(flip[t - 1] + 1)] if mirrored else board.index(t)) << 4 * i
                n = k >> 4
                i = blocks[g][kinds[HIGH + n]] + 16 * kinds[LOW + n] + (k & 15) - ROWS
                excess = (kinds[LEAST + i // 4] - 32) // 3 ** (i % 4) % 3
                if odd[flip[z] if mirrored else z][fill(k)]:
                    excess |= 1  # the least that is odd
                    k |= ODD
                elif excess == 1:
                    excess = 2
                slack += excess if mirrored else -excess
                node.append(k)
        if slack > 0:
            w += 80 if w < 80 else 16
        stack = [node + [made, board, turns[w], abs(slack)]]
        wait = []
        if made:  # the way back to where it started early is two moves longer: next layer
            w = 5 * z + near[z].index(w % 16) + 80 * (slack > 0)
            wait = [node + [1, board[:16] + b'\x11', turns[w], abs(slack)]]
        opened = []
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
                opened.append(node)
                made = node[6] + 2
                left = node[9]
                for q, moves in node[8]:
                    g, d, tight, rest = moves[board[q]]
                    k = node[g] ^ d
                    if tight[kinds[k] or fill(k)] is (k < 0):
                        h, e, other, ways, _, change = rest
                        m = node[h] ^ e
                        if other[kinds[m] or fill(m)] is (m < 0):
                            slack = left
                        elif left:
                            slack = left - 1
                            m ^= ODD
                        else:
                            continue
                        was = node[g]
                        too = node[h]
                        node[g] = k  # until its ways on are done
                        node[h] = m
                        for q, moves in ways:
                            t = board[q]
                            i, d, tight, rest = moves[t]
                            k = node[i] ^ d
                            if tight[kinds[k] or fill(k)] is (k < 0):
                                j, e, other, ways, _, _ = rest
                                m = node[j] ^ e
                                if other[kinds[m] or fill(m)] is (m < 0):
                                    fresh = node[:]
                                    fresh[9] = slack
                                elif slack:
                                    m ^= ODD
                                    fresh = node[:]
                                    fresh[9] = slack - 1
                                else:
                                    continue
                                fresh[i] = k
                                fresh[j] = m
                                fresh[6] = made
                                fresh[7] = board.translate(change[t])
                                fresh[8] = ways
                                stack.append(fresh)
                        node[g] = was
                        node[h] = too
            elif ripe:  # pairs of moves too long for the last layer that fit this one
                node = ripe.pop()
                board = node[7]
                more = len(node) - 9  # layers since it was opened
                again = False
                for q, moves in node[8]:
                    g, d, tight, (h, e, other, ways, _, change) = moves[board[q]]
                    was = node[g]
                    too = node[h]
                    k = was ^ d
                    m = too ^ e
                    a = more  # how often each reading may still rise
                    b = more + node[9]
                    if tight[kinds[k] or fill(k)] is not (k < 0):
                        k ^= ODD
                        a -= 1
                    if other[kinds[m] or fill(m)] is not (m < 0):
                        m ^= ODD
                        b -= 1
                    node[g] = k
                    node[h] = m
                    for q, moves in ways:
                        t = board[q]
                        i, d, tight, rest = moves[t]
                        k = node[i] ^ d
                        x = a
                        if tight[kinds[k] or fill(k)] is not (k < 0):
                            if not x:
                                again = True
                                continue
                            k ^= ODD
                            x -= 1
                        elif x and b > 1:
                            continue  # done before
                        j, e, other, ways, swapped, _ = rest
                        m = node[j] ^ e
                        y = b
                        if other[kinds[m] or fill(m)] is not (m < 0):
                            if not y:
                                again = True
                                continue
                            m ^= ODD
                            y -= 1
                        if x and y:
                            continue  # done before
                        fresh = node[:10]
                        fresh[i] = k
                        fresh[j] = m
                        fresh[6] += 2
                        fresh[7] = board.translate(change[t])
                        fresh[8] = swapped if x else ways  # with x left, the other reading is tight
                        fresh[9] = x or y
                        stack.append(fresh)
                    node[g] = was
                    node[h] = too
                if again:
                    opened.append(node + [None])
            else:  # next layer, two moves longer, the nodes nearest home first
                ripe = opened
                ripe.sort(key=lambda node: node[6])
                opened = []
                stack = wait
                wait = []
        answers.append(node[6])

    folder = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    with open(os.path.join(folder, name[:-3] + '.out'), 'wb', 0) as f:
        f.write(''.join(f'{n}\n' for n in answers).encode())


gc.disable()  # nothing here is a cycle, and the run is short
main()
os._exit(0)  # the answers are written and closed; do not tidy up memory object by object
