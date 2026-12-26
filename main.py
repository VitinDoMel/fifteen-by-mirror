"""Fewest moves for 4 by 4 sliding puzzles: an exact, layered A* search.

The bound adds up exact pattern distances of three groups of five tiles, each with the
blank tracked, read twice: on the board and on its mirror image. tools/make_tables.py
works the tables out and says how tables.txt is laid out. A move changes each reading by
exactly one, up or down, so the parity of the excess over the plain steps is all we keep.
"""
import gc
import os

# The place of a pattern: 4 bits for the cell of each tile, the inner one lowest, then the
# group, then one bit set when the excess is odd.
ODD = 1 << 22


def main():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tables.txt'), 'rb') as f:
        text = f.read()
    groups = (1, 2, 3, 6, 7), (13, 5, 9, 10, 14), (4, 8, 11, 12, 15)  # inner tile first
    cells = range(16)
    flip = [c % 4 * 4 + c // 4 for c in cells]  # the cell a cell is mirrored to
    part = {t: (g, k) for g, group in enumerate(groups) for k, t in enumerate(group)}

    # Numbers 0 to 119 are written as the characters 1 to 127 that end no line.
    back = bytes([0, *range(9)]) + bytes(4) + bytes(range(9, 23)) + bytes(3) + bytes(range(23, 120)) + bytes(128)
    numbers = bytearray(393216)
    numbers[::2] = text[196608:393216].translate(back)
    numbers[1::2] = text[:196608].translate(back)
    numbers = memoryview(numbers).cast('H')  # 256 * HIGH + LOW
    row = []
    first = []
    at = 393216
    for count in (10709, 8610, 8786):
        rows = []
        for a in range(at, at + 16 * count, 1920):
            rows += [text[i:i + 16] for i in range(a, a + 1920, 16)]
            rows += [b''] * 136
        row.append(rows.__getitem__)
        first.append(at)
        at += 16 * count
    least = at
    parity = [text[i:i + 128] for i in range(len(text) - 2048, len(text), 128)]
    # falls[q][kind]: with the blank on q, is the parity what it must be if the distance fell
    even = bytes(c == 50 for c in range(256))
    odd = bytes(c == 51 for c in range(256))
    falls = [tuple(p.translate(even) + p.translate(odd)) for p in parity]

    # The kind of a pattern by its place, 128 more where the excess is odd. Written 256
    # places at a time, when first asked for: a search sees less than half of them.
    kinds = bytearray(2 * ODD)
    raised = bytes(range(128, 256)) * 2

    def fill(k):
        a = k & ODD - 256
        n = a >> 4
        block = b''.join(map(row[a >> 20], numbers[n:n + 16]))
        kinds[a:a + 256] = block
        a |= ODD
        kinds[a:a + 256] = block.translate(raised)
        return kinds[k]

    near = [[q for q in (z - 4, z - 1, z + 1, z + 4)
             if 0 <= q < 16 and (q % 4 == z % 4 or q // 4 == z // 4)] for z in cells]
    swap = [bytes([t if c == 0 else 0 if c == t else c for c in range(256)]) for t in range(16)]

    # turns[w]: the ways on for the blank, w = 80 * (is the mirror the tight reading) + 5 * cell
    # + side it came from. The tight reading is the larger one, and is looked at first.
    turns = [[] for _ in range(160)]
    for z in cells:
        for i, q in enumerate(near[z]):
            side = 5 * q + near[q].index(z)
            plain, mirror = [None], [None]
            for home in range(15):
                if z // 4 == q // 4:
                    away = abs(home % 4 - z % 4) > abs(home % 4 - q % 4)
                else:
                    away = abs(home // 4 - z // 4) > abs(home // 4 - q // 4)
                g, k = part[home + 1]
                h, m = part[flip[home] + 1]
                d = (z ^ q) << 4 * k | ODD * away
                e = (flip[z] ^ flip[q]) << 4 * m | ODD * away
                plain.append((g, d, h + 3, e, side, swap[home + 1]))
                mirror.append((h + 3, e, g, d, side + 80, swap[home + 1]))
            for p in range(5):
                if p != i:
                    turns[5 * z + p].append((q, falls[q], falls[flip[q]], plain))
                    turns[5 * z + p + 80].append((q, falls[flip[q]], falls[q], mirror))
    dark = [(w % 80 // 5 // 4 + w % 80 // 5 % 4) % 2 == 0 for w in range(160)]
    goal = bytes([*range(1, 16), 0])

    folder = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    name = next(n for n in os.listdir(folder) if n.endswith('.in'))
    with open(os.path.join(folder, name), 'rb') as f:
        given = bytes(map(int, f.read().split()))
    answers = []
    for start in range(0, len(given), 16):
        board = given[start:start + 16]
        z = board.index(0)
        # A node: the six places, moves made, board, w, slack. The slack is how far the
        # looser reading lies below the tight one, in steps of two moves.
        node = []
        slack = 0
        for mirrored in (0, 1):
            for g, group in enumerate(groups):
                k = g << 20
                for i, t in enumerate(group):
                    k |= (flip[board.index(flip[t - 1] + 1)] if mirrored else board.index(t)) << 4 * i
                n = numbers[k >> 4]
                i = first[g] - 393216 + 16 * (120 * (n >> 8) + (n & 255)) + (k & 15)
                excess = text[least + i // 3] - 32 >> 2 * (i % 3) & 3
                if (excess ^ parity[flip[z] if mirrored else z][text[393216 + i]]) & 1:
                    excess += 1
                slack += excess if mirrored else -excess
                node.append(k | ODD * (excess & 1))
        stack = [node + [0, board, 5 * z + 4 + 80 * (slack > 0), abs(slack)]]
        later = [[] for _ in range(99)]
        seen = set()
        ripe = []
        while True:
            if stack:
                node = stack.pop()
            elif ripe:  # moves too long for the last layer fit this one, whatever they did
                node = ripe.pop()
                board = node[7]
                slack = node[9]
                for q, tight, other, moves in turns[node[8]]:
                    g, d, h, e, w, change = moves[board[q]]
                    k = node[g] ^ d
                    m = node[h] ^ e
                    x = tight[kinds[k] or fill(k)]
                    y = other[kinds[m] or fill(m)]
                    if x and (y or slack):
                        continue  # done in the last layer
                    fresh = node[:]
                    fresh[g] = k if x else k ^ ODD
                    fresh[h] = m if y else m ^ ODD
                    fresh[6] += 1
                    fresh[7] = board.translate(change)
                    if x:  # only the other reading rose, so now it is the tight one
                        fresh[8] = w + 80 if w < 80 else w - 80
                        fresh[9] = 1
                    else:
                        fresh[8] = w
                        fresh[9] = slack + y
                    stack.append(fresh)
                continue
            else:  # next layer, two moves longer, the nodes nearest home first
                ripe = [node for nodes in later for node in nodes]
                later = [[] for _ in range(99)]
                continue
            board = node[7]
            w = node[8]
            if dark[w]:
                if board in seen:
                    continue
                seen.add(board)
                if board == goal:
                    break
            made = node[6]
            later[made].append(node)
            made += 1
            for q, tight, other, moves in turns[w]:
                g, d, h, e, w, change = moves[board[q]]
                k = node[g] ^ d
                if tight[kinds[k] or fill(k)]:
                    m = node[h] ^ e
                    if other[kinds[m] or fill(m)]:
                        fresh = node[:]
                    elif node[9]:
                        m ^= ODD
                        fresh = node[:]
                        fresh[9] -= 1
                    else:
                        continue
                    fresh[g] = k
                    fresh[h] = m
                    fresh[6] = made
                    fresh[7] = board.translate(change)
                    fresh[8] = w
                    stack.append(fresh)
        answers.append(node[6])

    folder = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    with open(os.path.join(folder, name[:-3] + '.out'), 'wb') as f:
        f.write(''.join(f'{n}\n' for n in answers).encode())


gc.disable()  # nothing here is a cycle, and the run is short
main()
os._exit(0)  # the answers are written and closed; do not tidy up memory object by object
