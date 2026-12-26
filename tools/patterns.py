"""Exact pattern distances with the blank tracked, worked out by breadth-first search.

A pattern is where the tiles of one group stand. Its distance is the fewest moves
of those tiles that bring them all home, given which of the free regions the blank
is in (the blank crosses free cells, and cells of other tiles, at no cost). Groups
that share no tile can be added up, and the sum never overshoots the true number
of moves. Each move changes a distance by exactly one, up or down.
"""

NEXT = [[q for q, ok in ((z - 4, z > 3), (z - 1, z % 4), (z + 1, z % 4 < 3), (z + 4, z < 12)) if ok]
        for z in range(16)]


def steps_home(tile, cell):
    goal = tile - 1
    return abs(goal // 4 - cell // 4) + abs(goal % 4 - cell % 4)


def region_finder():
    """regions(occupied)[cell] is the bit set of free cells joined to `cell`."""
    known = {}

    def regions(occupied):
        found = known.get(occupied)
        if found is None:
            found = [0] * 16
            for start in range(16):
                if occupied >> start & 1 or found[start]:
                    continue
                bits, todo = 1 << start, [start]
                while todo:
                    for q in NEXT[todo.pop()]:
                        if not (occupied | bits) >> q & 1:
                            bits |= 1 << q
                            todo.append(q)
                for cell in range(16):
                    if bits >> cell & 1:
                        found[cell] = bits
            known[occupied] = found
        return found

    return regions


def distances(tiles):
    """{pattern: {region bits: distance}}; tile k of the group stands at pattern >> 4*k & 15."""
    regions = region_finder()
    goal = sum((t - 1) << 4 * k for k, t in enumerate(tiles))
    occupied = sum(1 << (t - 1) for t in tiles)
    level = [(goal, occupied, regions(occupied)[15])]
    dist = {goal: {level[0][2]: 0}}
    shifts = [4 * k for k in range(len(tiles))]
    moves = 0
    while level:
        moves += 1
        following = []
        for pattern, occupied, region in level:
            for shift in shifts:
                cell = pattern >> shift & 15
                for free in NEXT[cell]:
                    if region >> free & 1:
                        p = pattern + (free - cell << shift)
                        o = occupied ^ 1 << cell ^ 1 << free
                        r = regions(o)[cell]
                        known = dist.get(p)
                        if known is None:
                            dist[p] = {r: moves}
                        elif r in known:
                            continue
                        else:
                            known[r] = moves
                        following.append((p, o, r))
        level = following
    return dist
