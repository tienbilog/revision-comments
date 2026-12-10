"""Cue recognizer: regular expressions -> e-NFA (Thompson) -> DFA (subset construction).

The DFA reads one lowercase word character by character and outputs its cue
symbol (p, c, n, b, m, s, o, ?) or x (other word) if it ends in a non-accepting state.
Supported regex syntax: literals, |, *, +, ?, ( ), [a-z] classes, \\ escape.
"""
import re
from collections import defaultdict

LEXICON = {
    "p": {"good", "clear", "great", "excellent", "strong", "nice", "impressive", "thorough", "solid",
          "improved", "concise", "complete", "relevant", "well-written", "appropriate", "accurate", "organized",
          "coherent", "sufficient", "effective", "comprehensive", "logical", "polished"},
    "c": {"unclear", "poor", "weak", "confusing", "wrong", "missing", "incorrect", "lacking", "vague",
          "inconsistent", "incomplete", "error", "errors", "problem", "problems", "issue", "issues", "flawed",
          "bad", "unsupported", "redundant", "inadequate", "ambiguous", "irrelevant", "insufficient", "shallow",
          "problematic"},
    "n": {"not", "no", "never", "without", "cannot", "none", "neither", "nor", "cant", "isnt", "arent", "dont",
          "doesnt", "wont"},
    "b": {"but", "however", "although", "though", "yet", "while", "whereas", "nevertheless"},
    "m": {"must", "need", "needs", "required", "require", "requires", "necessary", "mandatory", "essential",
          "shall", "critical", "urgent", "immediately", "fix", "resolve", "must-fix"},
    "s": {"should", "recommend", "recommended", "suggest", "suggested", "consider", "reconsider", "advise",
          "advisable", "ought", "revise", "revised", "improve", "clarify", "expand", "strengthen", "rewrite",
          "address", "should-fix"},
    "o": {"optional", "maybe", "could", "might", "perhaps", "may", "optionally", "possibly", "minor",
          "preferably", "ideally", "whenever"},
}

# One regular expression per cue symbol.
CUE_REGEX = {sym: "(" + "|".join(sorted(words)) + ")" for sym, words in LEXICON.items()}
CUE_REGEX["n"] += "|[a-z]*n't"      # contractions: isn't, doesn't, can't ...
CUE_REGEX["?"] = r"\?"

PRECEDENCE = ["?", "n", "b", "m", "s", "o", "c", "p"]  # tie-break if two classes accept one word


# ---------------------------------------------------------------- e-NFA
class NFA:
    def __init__(self):
        self.n = 0
        self.eps = defaultdict(set)
        self.mv = defaultdict(lambda: defaultdict(set))

    def state(self):
        self.n += 1
        return self.n - 1

    def add_eps(self, a, b):
        self.eps[a].add(b)

    def add(self, a, ch, b):
        self.mv[a][ch].add(b)

    def alphabet(self):
        return sorted({ch for m in self.mv.values() for ch in m})


class Parser:
    """Recursive-descent regex parser that builds Thompson fragments (start, end)."""

    def __init__(self, rx, nfa):
        self.rx, self.i, self.nfa = rx, 0, nfa

    def peek(self):
        return self.rx[self.i] if self.i < len(self.rx) else None

    def eat(self):
        c = self.rx[self.i]
        self.i += 1
        return c

    def parse(self):
        frag = self.alt()
        if self.i != len(self.rx):
            raise ValueError(f"Unexpected '{self.peek()}' at {self.i} in regex")
        return frag

    def lit(self, chars):
        s, e = self.nfa.state(), self.nfa.state()
        for ch in chars:
            self.nfa.add(s, ch, e)
        return s, e

    def alt(self):
        frags = [self.concat()]
        while self.peek() == "|":
            self.eat()
            frags.append(self.concat())
        if len(frags) == 1:
            return frags[0]
        s, e = self.nfa.state(), self.nfa.state()
        for a, b in frags:
            self.nfa.add_eps(s, a)
            self.nfa.add_eps(b, e)
        return s, e

    def concat(self):
        frag = None
        while self.peek() not in (None, "|", ")"):
            f = self.repeat()
            if frag is None:
                frag = f
            else:
                self.nfa.add_eps(frag[1], f[0])
                frag = (frag[0], f[1])
        if frag is None:  # empty regex
            s, e = self.nfa.state(), self.nfa.state()
            self.nfa.add_eps(s, e)
            frag = (s, e)
        return frag

    def repeat(self):
        a, b = self.atom()
        while self.peek() in ("*", "+", "?"):
            op = self.eat()
            s, e = self.nfa.state(), self.nfa.state()
            self.nfa.add_eps(s, a)
            self.nfa.add_eps(b, e)
            if op in ("*", "?"):
                self.nfa.add_eps(s, e)
            if op in ("*", "+"):
                self.nfa.add_eps(b, a)
            a, b = s, e
        return a, b

    def atom(self):
        c = self.eat()
        if c == "(":
            f = self.alt()
            if self.peek() != ")":
                raise ValueError("Missing ')' in regex")
            self.eat()
            return f
        if c == "[":
            chars = set()
            while self.peek() != "]":
                lo = self.eat()
                if self.peek() == "-" and self.rx[self.i + 1] != "]":
                    self.eat()
                    hi = self.eat()
                    chars |= {chr(x) for x in range(ord(lo), ord(hi) + 1)}
                else:
                    chars.add(lo)
            self.eat()
            return self.lit(chars)
        if c == "\\":
            c = self.eat()
        return self.lit(c)


def build_nfa(cue_regex):
    """Combine all cue regexes under one start state; return (nfa, start, accept_map)."""
    nfa = NFA()
    start = nfa.state()
    accept = {}
    for sym, rx in cue_regex.items():
        s, e = Parser(rx, nfa).parse()
        nfa.add_eps(start, s)
        accept[e] = sym
    return nfa, start, accept


# ---------------------------------------------------------------- DFA
def _closure(nfa, states):
    stack, seen = list(states), set(states)
    while stack:
        for t in nfa.eps[stack.pop()]:
            if t not in seen:
                seen.add(t)
                stack.append(t)
    return frozenset(seen)


class DFA:
    def __init__(self, delta, label, start, dead, alphabet):
        self.delta, self.label, self.start, self.dead = delta, label, start, dead
        self.alphabet = set(alphabet)

    @property
    def size(self):
        return len(self.delta)

    def run(self, word):
        q = self.start
        for ch in word:
            q = self.delta[q][ch] if ch in self.alphabet else self.dead
        return self.label.get(q, "x")


def subset_construction(nfa, start, accept):
    alphabet = nfa.alphabet()
    s0 = _closure(nfa, {start})
    ids, queue = {s0: 0}, [s0]
    delta, label = {}, {}
    while queue:
        S = queue.pop(0)
        i = ids[S]
        syms = {accept[q] for q in S if q in accept}
        if len(syms) > 1:
            syms = {min(syms, key=PRECEDENCE.index)}
        if syms:
            label[i] = syms.pop()
        delta[i] = {}
        for ch in alphabet:
            T = _closure(nfa, {t for q in S for t in nfa.mv[q].get(ch, ())})
            if T not in ids:
                ids[T] = len(ids)
                queue.append(T)
            delta[i][ch] = ids[T]
    return DFA(delta, label, 0, ids[frozenset()], alphabet)


def build_recognizer(cue_regex=CUE_REGEX):
    nfa, start, accept = build_nfa(cue_regex)
    return subset_construction(nfa, start, accept)


DFA_RECOGNIZER = build_recognizer()

_TOKEN_RE = re.compile(r"[a-z]+(?:[-'][a-z]+)*|\?")


def recognize(text):
    """Input layer split (words and '?') + DFA classification. Returns [(word, symbol)]."""
    words = _TOKEN_RE.findall(text.lower().replace("\u2019", "'"))
    return [(w, DFA_RECOGNIZER.run(w)) for w in words]
