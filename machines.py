"""Cue recognizer + Tone (MT) and Priority (MP) Moore machines.

Sigma = {p, c, n, b, m, s, o, ?, x}
The cue recognizer (regex -> e-NFA -> DFA) lives in recognizer.py.
"""
SIGMA = ["p", "c", "n", "b", "m", "s", "o", "?", "x"]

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


TONE = Moore({
    "T0":  ("Neutral",  "T0",  {"p": "T1", "c": "T2", "n": "T0n"}),
    "T1":  ("Positive", "T1",  {"c": "T3", "n": "T1n"}),
    "T2":  ("Negative", "T2",  {"p": "T3", "n": "T2n"}),
    "T3":  ("Mixed",    "T3",  {"n": "T3n"}),
    "T0n": ("Neutral",  "T0n", {"p": "T2", "c": "T1", "b": "T0"}),
    "T1n": ("Positive", "T1n", {"p": "T3", "c": "T1", "b": "T1"}),
    "T2n": ("Negative", "T2n", {"p": "T2", "c": "T3", "b": "T2"}),
    "T3n": ("Mixed",    "T3n", {"p": "T3", "c": "T3", "b": "T3"}),
}, "T0")

# RN --b--> R0 follows Figure 4 (Table 2 in the proposal says RN; see inconsistency #1)
PRIORITY = Moore({
    "R0": ("None",       "R0", {"n": "RN", "m": "R3", "s": "R2", "o": "R1", "?": "RQ"}),
    "R1": ("Optional",   "R1", {"m": "R3", "s": "R2", "?": "RQ"}),
    "R2": ("Should-fix", "R2", {"m": "R3", "?": "RQ"}),
    "R3": ("Must-fix",   "R3", {"?": "RQ"}),
    "RQ": ("Question",   "RQ", {"m": "R3", "s": "R2", "o": "R1"}),
    "RN": ("None",       "RN", {"b": "R0", "m": "R1", "s": "R1", "o": "R3", "?": "RQ"}),
}, "R0")

PRIORITY_ORDER = ["Must-fix", "Should-fix", "Optional", "Question", "None"]


def screen(comment):
    cues = recognize(comment)
    syms = [s for _, s in cues]
    t_trace, tone = TONE.run(syms)
    p_trace, priority = PRIORITY.run(syms)
    return {
        "tone": tone,
        "priority": priority,
        "trace": [
            {"word": w, "symbol": s, "tone_state": t_trace[i + 1], "priority_state": p_trace[i + 1]}
            for i, (w, s) in enumerate(cues)
        ],
    }
