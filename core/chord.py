"""Optional three-button chord: buffer participating buttons for a configurable interval."""
class Chord:
    def __init__(self, indices, window=.25, debug=False):
        self.indices = indices
        self.window = window
        self.debug = debug
        self.phase = 'idle'
        self.deadline = 0
        self.seen = set()
        self.ready = False
        self.repeat_armed = False
    def filter(self, states, raw, now, online):
        out = list(states)
        held = {i for i in self.indices if states[i]}
        any_raw = any(raw[i] for i in self.indices)
        if not online:
            self.phase = 'blocked'; self.seen.clear(); self.ready = False; self.repeat_armed = False
        if self.phase == 'blocked':
            if online and not any_raw and not held: self.phase = 'idle'; self.ready = True
            for i in self.indices: out[i] = False
            return out, False
        if not self.ready:
            if not any_raw and not held: self.ready = True
            for i in self.indices: out[i] = False
            return out, False
        if self.phase == 'idle' and held:
            self.phase = 'waiting'; self.deadline = now + self.window; self.seen = set()
        if self.phase == 'waiting':
            self.seen.update(held)
            if len(held) == len(self.indices) and now <= self.deadline:
                self.phase = 'consumed'
                self.repeat_armed = False
                if self.debug: print('Profile chord: recognized; switching now')
                for i in self.indices: out[i] = False
                return out, True
            elif now >= self.deadline or (not any_raw and not held):
                if self.debug: print('Profile chord: incomplete; normal actions restored')
                self.phase = 'normal' if held or any_raw else 'idle'
                for i in self.seen: out[i] = True
                self.seen.clear()
                return out, False
            for i in self.indices: out[i] = False
        if self.phase == 'consumed':
            for i in self.indices: out[i] = False
            if not any_raw and not held:
                self.phase = 'idle'; self.seen.clear(); self.repeat_armed = False
                return out, False
            if len(held) < len(self.indices):
                self.repeat_armed = True
            elif self.repeat_armed:
                self.repeat_armed = False
                if self.debug: print('Profile chord: repeat press; switching now')
                return out, True
        if self.phase == 'normal' and not any_raw and not held: self.phase = 'idle'
        return out, False
