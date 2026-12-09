"""Cue recognizer + Tone (MT) and Priority (MP) Moore machines.

Sigma = {p, c, n, b, m, s, o, ?, x}
The cue recognizer (regex -> e-NFA -> DFA) lives in recognizer.py.
"""
SIGMA = ["p", "c", "n", "b", "m", "s", "o", "?", "x"]

from collections import deque
from functools import lru_cache
from itertools import product as _all_strings

from recognizer import recognize  # noqa: E402  (regex -> e-NFA -> DFA)


class Moore:
    def __init__(self, spec, start):
        # spec: state -> (output, default_next, {symbol: next})
        self.spec, self.start = spec, start

    def delta(self, state, sym):
        _, default, over = self.spec[state]
        return over.get(sym, default)

    def lam(self, state):
        return self.spec[state][0]

    def run(self, symbols):
        trace = [self.start]
        for s in symbols:
            trace.append(self.delta(trace[-1], s))
        return trace, self.lam(trace[-1])

    def table(self):
        return {q: {s: self.delta(q, s) for s in SIGMA} for q in self.spec}

    def output_after(self, state, symbols):
        """Output of the machine if it were started in `state` and read `symbols`."""
        for s in symbols:
            state = self.delta(state, s)
        return self.lam(state)

    def reachable(self):
        """States reachable from the start state, in the order they were defined."""
        seen, stack = {self.start}, [self.start]
        while stack:
            q = stack.pop()
            for s in SIGMA:
                t = self.delta(q, s)
                if t not in seen:
                    seen.add(t)
                    stack.append(t)
        return [q for q in self.spec if q in seen]

    @classmethod
    def from_table(cls, outputs, table, start):
        """Build a Moore machine from full tables: outputs[q] and table[q][symbol]."""
        spec = {q: (outputs[q], table[q][SIGMA[-1]], dict(table[q])) for q in outputs}
        return cls(spec, start)


TONE = Moore({
    "Neutral":  ("Neutral",  "Neutral",  {"p": "Positive", "c": "Negative", "n": "Neutral (negation pending)"}),
    "Positive":  ("Positive", "Positive",  {"c": "Mixed", "n": "Positive (negation pending)"}),
    "Negative":  ("Negative", "Negative",  {"p": "Mixed", "n": "Negative (negation pending)"}),
    "Mixed":  ("Mixed",    "Mixed",  {"n": "Mixed (negation pending)"}),
    "Neutral (negation pending)": ("Neutral",  "Neutral (negation pending)", {"p": "Negative", "c": "Positive", "b": "Neutral"}),
    "Positive (negation pending)": ("Positive", "Positive (negation pending)", {"p": "Mixed", "c": "Positive", "b": "Positive"}),
    "Negative (negation pending)": ("Negative", "Negative (negation pending)", {"p": "Negative", "c": "Mixed", "b": "Negative"}),
    "Mixed (negation pending)": ("Mixed",    "Mixed (negation pending)", {"p": "Mixed", "c": "Mixed", "b": "Mixed"}),
}, "Neutral")

# "None (negation pending)" --b--> "None" follows Figure 4 (Table 2 in the proposal says it stays; see inconsistency #1)
# State names are human-readable: "(negation pending)" means a negation was just read, so the next cue is flipped.
PRIORITY = Moore({
    "None": ("None",       "None", {"n": "None (negation pending)", "m": "Must-fix", "s": "Should-fix", "o": "Optional", "?": "Question"}),
    "Optional": ("Optional",   "Optional", {"m": "Must-fix", "s": "Should-fix", "?": "Question"}),
    "Should-fix": ("Should-fix", "Should-fix", {"m": "Must-fix", "?": "Question"}),
    "Must-fix": ("Must-fix",   "Must-fix", {"?": "Question"}),
    "Question": ("Question",   "Question", {"m": "Must-fix", "s": "Should-fix", "o": "Optional"}),
    "None (negation pending)": ("None",       "None (negation pending)", {"b": "None", "m": "Optional", "s": "Optional", "o": "Must-fix", "?": "Question"}),
}, "None")

# Display names for the cue symbols (the machines still work on the short symbols above)
SYMBOL_LABELS = {
    "p": "Praise", "c": "Criticism", "n": "Negation", "b": "Contrast", "m": "Must",
    "s": "Should", "o": "Optional", "?": "Question mark", "x": "Other",
}

PRIORITY_ORDER = ["Must-fix", "Should-fix", "Optional", "Question", "None"]


# ---------------------------------------------------------------- Myhill-Nerode minimization
def _pair(order, a, b):
    return (a, b) if order[a] < order[b] else (b, a)


def minimize(m):
    """Myhill-Nerode table-filling minimization of a Moore machine.

    Two states p and q are equivalent iff lam(delta*(p, w)) == lam(delta*(q, w)) for every
    string w. A pair is marked as distinguishable when its outputs differ (witness = the empty
    string) or when some symbol a sends it to an already marked pair (witness = a + that
    pair's witness). Marking runs in rounds, so every witness is a shortest distinguishing
    string. Pairs that stay unmarked are equivalent and are merged into one state.
    """
    states = m.reachable()  # unreachable states are dropped first
    order = {q: i for i, q in enumerate(states)}
    pairs = [(a, b) for i, a in enumerate(states) for b in states[i + 1:]]
    witness = {p: [] for p in pairs if m.lam(p[0]) != m.lam(p[1])}
    rounds = 1  # round 1 separates the states whose outputs differ
    while True:
        new = {}
        for a, b in pairs:
            if (a, b) in witness:
                continue
            for s in SIGMA:
                x, y = m.delta(a, s), m.delta(b, s)
                if x != y and _pair(order, x, y) in witness:
                    new[(a, b)] = [s] + witness[_pair(order, x, y)]
                    break
        if not new:
            break
        witness.update(new)
        rounds += 1

    classes = []
    for q in states:
        for c in classes:
            if (c[0], q) not in witness:
                c.append(q)
                break
        else:
            classes.append([q])

    name = {q: " / ".join(c) for c in classes for q in c}
    outputs = {name[c[0]]: m.lam(c[0]) for c in classes}
    table = {name[c[0]]: {s: name[m.delta(c[0], s)] for s in SIGMA} for c in classes}
    return {
        "machine": Moore.from_table(outputs, table, name[m.start]),
        "classes": classes,
        "witness": witness,
        "rounds": rounds,
        "unreachable": [q for q in m.spec if q not in order],
    }


def equivalent(a, b):
    """Exact check that two Moore machines give the same output on every input string.

    Walks every reachable pair of states breadth first. Returns (True, None), or
    (False, shortest string on which the outputs differ).
    """
    start = (a.start, b.start)
    seen, queue = {start}, deque([(start, [])])
    while queue:
        (x, y), w = queue.popleft()
        if a.lam(x) != b.lam(y):
            return False, w
        for s in SIGMA:
            nxt = (a.delta(x, s), b.delta(y, s))
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, w + [s]))
    return True, None


# ---------------------------------------------------------------- Product machine
def product(a, b):
    """Product machine a x b. States are the reachable pairs (x, y); the output is (lam_a(x), lam_b(y))."""
    label = lambda x, y: f"({x}, {y})"
    start = (a.start, b.start)
    seen, queue = {start}, deque([start])
    outputs, table, pairs = {}, {}, {}
    while queue:
        x, y = queue.popleft()
        q = label(x, y)
        pairs[q] = (x, y)
        outputs[q] = (a.lam(x), b.lam(y))
        table[q] = {}
        for s in SIGMA:
            nxt = (a.delta(x, s), b.delta(y, s))
            table[q][s] = label(*nxt)
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    m = Moore.from_table(outputs, table, label(*start))
    m.pairs = pairs
    return m


PRODUCT = product(TONE, PRIORITY)


def check_product(max_len=5):
    """Run PRODUCT and the two machines side by side on every string up to max_len symbols."""
    tested = mismatches = 0
    for n in range(max_len + 1):
        for w in _all_strings(SIGMA, repeat=n):
            tested += 1
            if PRODUCT.run(w)[1] != (TONE.run(w)[1], PRIORITY.run(w)[1]):
                mismatches += 1
    return tested, mismatches


@lru_cache(maxsize=1)
def automata_report(max_len=5):
    """JSON-ready summary of the minimization and product-machine checks."""
    def describe(m, with_witnesses):
        r = minimize(m)
        same, _ = equivalent(m, r["machine"])
        info = {
            "states": len(m.spec),
            "reachable": len(m.reachable()),
            "unreachable": r["unreachable"],
            "minimal_states": len(r["classes"]),
            "merged": [c for c in r["classes"] if len(c) > 1],
            "rounds": r["rounds"],
            "equivalent": same,
        }
        if with_witnesses:  # pairs with the same output that only a longer string can tell apart
            info["distinguishing"] = [
                {
                    "a": a, "b": b, "output": m.lam(a),
                    "witness": [SYMBOL_LABELS[s] for s in w],
                    "a_after": m.output_after(a, w), "b_after": m.output_after(b, w),
                }
                for (a, b), w in r["witness"].items() if m.lam(a) == m.lam(b)
            ]
        return info

    tested, mismatches = check_product(max_len)
    prod = describe(PRODUCT, False)
    prod.update({
        "possible_pairs": len(TONE.spec) * len(PRIORITY.spec),
        "tested_strings": tested, "max_length": max_len, "mismatches": mismatches,
        "matches_side_by_side": mismatches == 0,
    })
    return {"tone": describe(TONE, True), "priority": describe(PRIORITY, True), "product": prod}


def screen(comment):
    cues = recognize(comment)
    syms = [s for _, s in cues]
    t_trace, tone = TONE.run(syms)
    p_trace, priority = PRIORITY.run(syms)
    pr_trace, (pr_tone, pr_priority) = PRODUCT.run(syms)  # product machine reads the same symbols
    return {
        "tone": pr_tone,
        "priority": pr_priority,
        # True when the product machine agrees with the two machines run side by side
        "verified": (pr_tone, pr_priority) == (tone, priority),
        "trace": [
            {
                "word": w, "symbol": SYMBOL_LABELS[s],
                "tone_state": t_trace[i + 1], "priority_state": p_trace[i + 1],
                "product_state": pr_trace[i + 1],
            }
            for i, (w, s) in enumerate(cues)
        ],
    }