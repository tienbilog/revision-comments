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


def screen(comment):
    cues = recognize(comment)
    syms = [s for _, s in cues]
    t_trace, tone = TONE.run(syms)
    p_trace, priority = PRIORITY.run(syms)
    return {
        "tone": tone,
        "priority": priority,
        "trace": [
            {"word": w, "symbol": SYMBOL_LABELS[s], "tone_state": t_trace[i + 1], "priority_state": p_trace[i + 1]}
            for i, (w, s) in enumerate(cues)
        ],
    }