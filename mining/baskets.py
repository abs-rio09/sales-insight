"""Bounded offline Apriori and FP-growth reference implementations.

Each transaction is a set of canonical item keys. These functions are not an
HTTP service or a production scheduler. Production must enforce tenant scope,
resource limits and authenticated access before calling a mining engine.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations
import csv
from pathlib import Path

MAX_ORDERS = 5000
MAX_ITEMS = 40
MAX_BASKET = 20


def transactions(path: Path) -> list[frozenset[str]]:
    orders = defaultdict(set)
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not row["order_id"] or not row["sku"]:
                raise ValueError("Fixture requires order_id and SKU")
            orders[row["order_id"]].add(row["sku"])
    return normalize(orders.values())


def normalize(baskets):
    result = []
    universe = set()
    for basket in baskets:
        items = frozenset(basket)
        if not items or len(items) > MAX_BASKET or any(not isinstance(x, str) or not x for x in items):
            raise ValueError("Invalid basket")
        result.append(items)
        universe.update(items)
        if len(result) > MAX_ORDERS or len(universe) > MAX_ITEMS:
            raise ValueError("Offline fixture limit exceeded")
    return result


def validate(min_count, max_size):
    if type(min_count) is not int or min_count < 1 or type(max_size) is not int or not 1 <= max_size <= 3:
        raise ValueError("min_count must be positive; max_size must be 1-3")


def apriori(baskets, min_count=10, max_size=3):
    validate(min_count, max_size)
    rows = normalize(baskets)
    single = Counter(x for row in rows for x in row)
    current = { (x,): n for x, n in single.items() if n >= min_count }
    result = dict(current)
    for size in range(2, max_size + 1):
        candidates = set()
        for a, b in combinations(sorted(current), 2):
            if a[:-1] != b[:-1]:
                continue
            joined = tuple(sorted(set(a) | set(b)))
            if len(joined) == size and all(c in current for c in combinations(joined, size - 1)):
                candidates.add(joined)
        counts = Counter(c for row in rows for c in combinations(sorted(row), size) if c in candidates)
        current = {c: n for c, n in counts.items() if n >= min_count}
        result.update(current)
        if not current:
            break
    return result


@dataclass
class Node:
    item: str | None
    count: int = 0
    parent: 'Node | None' = None
    children: dict = field(default_factory=dict)


def build_tree(weighted, min_count):
    counts = Counter()
    for row, weight in weighted:
        for item in row:
            counts[item] += weight
    freq = {x: n for x, n in counts.items() if n >= min_count}
    root = Node(None)
    headers = defaultdict(list)
    for row, weight in weighted:
        node = root
        for item in sorted((x for x in row if x in freq), key=lambda x: (-freq[x], x)):
            if item not in node.children:
                node.children[item] = Node(item, parent=node)
                headers[item].append(node.children[item])
            node = node.children[item]
            node.count += weight
    return freq, headers


def fp_growth(baskets, min_count=10, max_size=3):
    validate(min_count, max_size)
    rows = normalize(baskets)
    result = {}
    def mine(weighted, suffix):
        freq, headers = build_tree(weighted, min_count)
        for item in sorted(freq, key=lambda x: (freq[x], x)):
            pattern = suffix + (item,)
            result[tuple(sorted(pattern))] = freq[item]
            if len(pattern) == max_size:
                continue
            conditional = []
            for node in headers[item]:
                path = []
                parent = node.parent
                while parent is not None and parent.item is not None:
                    path.append(parent.item)
                    parent = parent.parent
                if path:
                    conditional.append((path, node.count))
            if conditional:
                mine(conditional, pattern)
    mine([(r, 1) for r in rows], ())
    return result


def brute_force(baskets, min_count=10, max_size=3):
    """Independent exhaustive containment oracle for small test fixtures."""
    validate(min_count, max_size)
    rows = normalize(baskets)
    universe = sorted(set().union(*rows)) if rows else []
    result = {}
    for k in range(1, max_size+1):
        for combo in combinations(universe, k):
            count = sum(set(combo) <= row for row in rows)
            if count >= min_count:
                result[combo] = count
    return result


def association_rules(counts, order_count, min_confidence=Fraction(2, 5), min_lift=Fraction(6, 5)):
    if order_count == 0:
        return []
    result = []
    for items, count in sorted(counts.items()):
        for size in range(1, len(items)):
            for a in combinations(items, size):
                b = tuple(x for x in items if x not in a)
                confidence = Fraction(count, counts[a])
                lift = confidence / Fraction(counts[b], order_count)
                if confidence >= min_confidence and lift >= min_lift:
                    result.append(dict(antecedent=list(a), consequent=list(b), count=count,
                        support=float(Fraction(count, order_count)), confidence=float(confidence), lift=float(lift)))
    return sorted(result, key=lambda x: (-x['lift'], -x['count'], x['antecedent'], x['consequent']))
