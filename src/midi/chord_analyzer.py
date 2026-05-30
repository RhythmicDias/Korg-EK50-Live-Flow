class ChordAnalyzer:
    NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    
    def __init__(self):
        self._active_notes = set()
        
    def note_on(self, note: int):
        self._active_notes.add(note)
        
    def note_off(self, note: int):
        self._active_notes.discard(note)
        
    def clear(self):
        self._active_notes.clear()
        
    def get_current_chord(self) -> str:
        if not self._active_notes:
            return ""
            
        # Get sorted unique pitch classes
        notes = sorted(list(self._active_notes))
        if len(notes) == 1:
            return self.NOTE_NAMES[notes[0] % 12]
            
        bass = notes[0]
        bass_name = self.NOTE_NAMES[bass % 12]
        
        # Calculate intervals from bass
        intervals = sorted({(n - bass) % 12 for n in notes})
        
        # Simple chord dictionary matching
        # 0 is always present (the bass)
        if intervals == [0, 4, 7]: return bass_name
        if intervals == [0, 3, 7]: return bass_name + "m"
        if intervals == [0, 4, 7, 10]: return bass_name + "7"
        if intervals == [0, 3, 7, 10]: return bass_name + "m7"
        if intervals == [0, 4, 7, 11]: return bass_name + "maj7"
        if intervals == [0, 5, 7]: return bass_name + "sus4"
        if intervals == [0, 2, 7]: return bass_name + "sus2"
        if intervals == [0, 3, 6]: return bass_name + "dim"
        if intervals == [0, 4, 8]: return bass_name + "aug"
        if intervals == [0, 4, 7, 9]: return bass_name + "6"
        if intervals == [0, 3, 7, 9]: return bass_name + "m6"
        if intervals == [0, 3, 6, 9]: return bass_name + "dim7"
        if intervals == [0, 3, 6, 10]: return bass_name + "m7b5"
        
        # Power chords
        if intervals == [0, 7]: return bass_name + "5"
        
        # Inversions: if not root position, try rotating the pitch classes to find a match
        # (This is a simplified approach, a more robust one would try all inversions)
        pcs = sorted({n % 12 for n in notes})
        # Check all rotations to find the root
        for i in range(len(pcs)):
            root = pcs[i]
            root_name = self.NOTE_NAMES[root]
            inv_intervals = sorted({(p - root) % 12 for p in pcs})
            
            if inv_intervals == [0, 4, 7]: return f"{root_name}/{bass_name}"
            if inv_intervals == [0, 3, 7]: return f"{root_name}m/{bass_name}"
            if inv_intervals == [0, 4, 7, 10]: return f"{root_name}7/{bass_name}"
            if inv_intervals == [0, 3, 7, 10]: return f"{root_name}m7/{bass_name}"
            if inv_intervals == [0, 4, 7, 11]: return f"{root_name}maj7/{bass_name}"
        
        # If no standard chord matched, just return the bass note with a generic "..."
        return bass_name + "..."
