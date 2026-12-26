"""Writes tables.txt, the pattern tables main.py reads. Run: python3 tools/make_tables.py

Three groups of five tiles. For each group the text keeps, for every place of the
group and every region the blank can be in, the parity of the excess: how far the
distance (see patterns.py) lies above the plain steps home, halved. A move changes
the distance by exactly one, so the parity tells which way it went.

How it is laid out, as one line: numbers are written as the 120 characters of SAFE.
  HIGH, LOW  per group 65,536 characters each, indexed by the cells of the four outer
             tiles (4 bits each): the number of a row, as block HIGH, place LOW
  ROWS       per group and cell of the inner tile, blocks of 120 characters: the kind
             of the pattern, that is its parity for each cell the blank may be on
  LEAST      the blocks of ROWS again, three to a block, 2 bits each above character 32:
             the least excess, or 3 if it is more (a lower bound is all the start needs)
  KINDS      32 rows of 128, indexed by the character of a kind: the parity it has with
             the blank on a cell ('2' or '3'), plain for 16 cells, then flipped for 16
Rows that agree wherever the tiles and the blank can be are kept once.
"""
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patterns import distances, steps_home

GROUPS = ((1, 2, 3, 6, 7), (13, 5, 9, 10, 14), (4, 8, 11, 12, 15))  # inner tile first
SAFE = bytes(c for c in range(1, 128) if c not in (10, 11, 12, 13, 28, 29, 30))  # none of them ends a line


def rows_of(tiles):
    """{outer cells: (care, plane 0, plane 1, plane 2)}, each 16 x 16 bits: inner cell, blank cell."""
    rows = {}
    for pattern, regions in distances(tiles).items():
        inner = pattern & 15
        steps = sum(steps_home(t, pattern >> 4 * k & 15) for k, t in enumerate(tiles))
        row = rows.setdefault(pattern >> 4, [0, 0, 0, 0])
        for region, distance in regions.items():
            excess = distance - steps >> 1
            here = region << 16 * inner
            row[0] |= here
            for plane in range(3):
                if excess >> plane & 1:
                    row[1 + plane] |= here
    return rows


def cells(care, plane):
    """(mask of blank cells that matter, their bits) for each inner cell."""
    return [(care >> s & 65535, plane >> s & care >> s & 65535) for s in range(0, 256, 16)]


def kinds_of(counts):
    """Few parity patterns (greedy) that between them fit every pattern of the three groups."""
    kinds = []
    for (mask, bits), _ in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        for i, (mask2, bits2) in enumerate(kinds):
            if not (bits ^ bits2) & mask & mask2:
                kinds[i] = (mask | mask2, bits | bits2)
                break
        else:
            kinds.append((mask, bits))
    return kinds


def merge(rows, kinds):
    """Gives each row a number. Rows share one when they agree on all cells both care
    about and every cell of the row they make together is still of one of the kinds."""
    known = {}

    def kind(cell):
        if cell not in known:
            mask, bits = cell
            known[cell] = next((i for i, (_, bits2) in enumerate(kinds) if not (bits ^ bits2) & mask), None)
        return known[cell]

    counts = Counter(tuple(row) for row in rows.values())
    kept, number = [], {}
    for row, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        care, a, b, c = row
        for i, (care2, a2, b2, c2) in enumerate(kept):
            if not ((a ^ a2) | (b ^ b2) | (c ^ c2)) & care & care2:
                both = care | care2, a | a2, b | b2, c | c2
                if all(kind(cell) is not None for cell in cells(*both[:2])):
                    kept[i] = both
                    break
        else:
            i = len(kept)
            kept.append(row)
        number[row] = i
    return kept, {outer: number[tuple(row)] for outer, row in rows.items()}


def main():
    with ProcessPoolExecutor(3) as pool:
        everything = list(pool.map(rows_of, GROUPS))
        kinds = kinds_of(Counter(cell for rows in everything for row in rows.values() for cell in cells(*row[:2])))
        print('kinds', len(kinds), flush=True)
        assert len(kinds) <= len(SAFE)
        merged = list(pool.map(merge, everything, [kinds] * 3))
    print('rows', [len(kept) for kept, _ in merged])
    high, low, planes, least = bytearray(), bytearray(), bytearray(), []
    for kept, number in merged:
        high += bytes(SAFE[number.get(outer, 0) // 120] for outer in range(65536))
        low += bytes(SAFE[number.get(outer, 0) % 120] for outer in range(65536))
        blocks = -(-len(kept) // 120)
        print('blocks', blocks)
        for inner in range(16):
            plane, lows = bytearray(SAFE[:1] * 120 * blocks), bytearray(120 * blocks)
            for i, (care, a, b, c) in enumerate(kept):
                mask, bits = cells(care, a)[inner]
                if mask:
                    plane[i] = SAFE[next(k for k, (_, bits2) in enumerate(kinds) if not (bits ^ bits2) & mask)]
                    lows[i] = min(3, min((a >> s & 1) + 2 * (b >> s & 1) + 4 * (c >> s & 1)
                                         for s in range(16 * inner, 16 * inner + 16) if care >> s & 1))
            planes += plane
            least += [lows[i:i + 120] for i in range(0, len(lows), 120)]
    text = high + low + planes
    least += [bytes(120)] * (-len(least) % 3)
    for i in range(0, len(least), 3):
        text += bytes(32 + x + 4 * y + 16 * z for x, y, z in zip(*least[i:i + 3]))
    for flip in (0, 1):
        for blank in range(16):
            row = bytearray(b'2' * 128)
            for k, (_, bits) in enumerate(kinds):
                row[SAFE[k]] = ord('2') | bits >> blank & 1 ^ flip
            text += row
    assert set(text) <= set(SAFE) and len(text.decode().splitlines()) == 1
    print('bytes', len(text))
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tables.txt'), 'wb') as f:
        f.write(text)


if __name__ == '__main__':
    main()
