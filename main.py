"""Fewest moves for 4 by 4 sliding puzzles: an exact, layered A* search.

The bound adds up exact pattern distances of three groups of five tiles, each with the
blank tracked, read twice: on the board and on its mirror image. tools/make_tables.py
works the tables out and says how tables.txt is laid out. A move changes each reading by
exactly one, up or down, so the parity of the excess over the plain steps is all we keep.
"""
import gc
import os

# The place of a pattern: 4 bits for the cell of its inner tile, one bit set when the
# excess is odd, 4 bits each for the cells of the outer tiles, then the group.
ODD = 16
SHIFT = 0, 5, 9, 13, 17


def main():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.txt'), 'rb', 0) as f:
        text = f.read()
    groups = (1, 2, 3, 6, 7), (13, 5, 9, 10, 14), (4, 8, 11, 12, 15)  # inner tile first
    cells = range(16)
    flip = [c % 4 * 4 + c // 4 for c in cells]  # the cell a cell is mirrored to
    part = {t: (g, k) for g, group in enumerate(groups) for k, t in enumerate(group)}

    # Numbers 0 to 119 are written as the characters 1 to 127 that end no line. HIGH gets the
    # number of its group's first block added, so that one number finds the row.
    back = [*range(-1, 9), *[0] * 4, *range(9, 23), *[0] * 3, *range(23, 120), *[0] * 128]
    first = 0, 90, 162
    high = b''.join([text[i << 16:i + 1 << 16].translate(bytes([c + n & 255 for c in back]))
                     for i, n in enumerate(first)])
    low = text[196608:393216].translate(bytes([c & 255 for c in back]))
    # A row: the kinds for the 16 cells of the inner tile, then the same with 128 added.
    rows = bytearray(906240)
    raised = bytes(range(128, 256)) * 2
    for n, blocks in zip(first, (90, 72, 74)):
        size = 120 * blocks
        for c in cells:
            i = 393216 + 1920 * n + size * c
            some = text[i:i + size]
            i = 3840 * n
            rows[i + c:i + 32 * size:32] = some
            rows[i + c + 16:i + 32 * size:32] = some.translate(raised)
    least = 846336
    parity = [text[i:i + 128] for i in range(len(text) - 4096, len(text) - 2048, 128)]
    # falls[q][kind]: with the blank on q, is the parity what it must be if the distance fell
    even = bytes([c == 50 for c in range(256)])
    odd = bytes([c == 51 for c in range(256)])
    falls = [tuple(p.translate(even) + p.translate(odd)) for p in parity]

    # The kind of a pattern by its place. Rows are copied in when first asked for: a search
    # sees about one in eight.
    kinds = bytearray(3 << 21)

    def fill(k, kinds=kinds, high=high, low=low, rows=rows):  # so they stay plain locals of main
        n = k >> 5
        i = 3840 * high[n] + 32 * low[n]
        n *= 32
        kinds[n:n + 32] = rows[i:i + 32]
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
            tight, other = falls[q], falls[flip[q]]
            plain, mirror = [None], [None]
            one = z ^ q
            two = flip[z] ^ flip[q]
            across = z // 4 == q // 4
            line = q % 4 if across else q // 4  # a tile from here goes away if its home is
            for g, k, h, m, x, y, change in tiles:  # on this line or on the far side of it
                home = x if across else y
                away = ODD if (home >= line if q > z else home <= line) else 0
                d = one << SHIFT[k] | away
                e = two << SHIFT[m] | away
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
                k = g << 21
                for t, shift in zip(group, SHIFT):
                    k |= (flip[board.index(flip[t - 1] + 1)] if mirrored else board.index(t)) << shift
                n = k >> 5
                i = first[g] * 15 + (k & 15) * (90, 72, 74)[g] + high[n]
                excess = text[least + i // 3 * 120 + low[n]] - 32 >> 2 * (i % 3) & 3
                if (excess ^ parity[flip[z] if mirrored else z][fill(k)]) & 1:
                    excess += 1
                slack += excess if mirrored else -excess
                node.append(k | ODD * (excess & 1))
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
                    if tight[kinds[k] or fill(k)]:
                        h, e, other, ways, _, change = rest
                        m = node[h] ^ e
                        if other[kinds[m] or fill(m)]:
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
                            if tight[kinds[k] or fill(k)]:
                                j, e, other, ways, _, _ = rest
                                m = node[j] ^ e
                                if other[kinds[m] or fill(m)]:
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
                    if not tight[kinds[k] or fill(k)]:
                        k ^= ODD
                        a -= 1
                    if not other[kinds[m] or fill(m)]:
                        m ^= ODD
                        b -= 1
                    node[g] = k
                    node[h] = m
                    for q, moves in ways:
                        t = board[q]
                        i, d, tight, rest = moves[t]
                        k = node[i] ^ d
                        x = a
                        if not tight[kinds[k] or fill(k)]:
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
                        if not other[kinds[m] or fill(m)]:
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
