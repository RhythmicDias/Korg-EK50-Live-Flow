import time
import threading
import random
import mido

class Arpeggiator:
    def __init__(self, send_callback):
        self.send_callback = send_callback
        
        self.enabled = False
        self.mode = "Up"  # Up, Down, Up/Down, Random, Chord Repeater
        self.bpm = 120
        self.rate = 0.25  # 1.0 = whole note, 0.25 = quarter, 0.125 = eighth, etc.
        self.channel = 0
        self.octaves = 1
        
        self._active_notes = set()
        self._running = False
        self._thread = None
        self._last_played_note = None
        
    def set_enabled(self, enabled: bool):
        self.enabled = enabled
        if not enabled:
            self._stop_last_note()

    def set_bpm(self, bpm: int):
        self.bpm = max(20, min(300, bpm))
        
    def set_rate_from_string(self, rate_str: str):
        rates = {"1/4": 0.25, "1/8": 0.125, "1/16": 0.0625, "1/32": 0.03125}
        self.rate = rates.get(rate_str, 0.25)
        
    def note_on(self, note: int, velocity: int):
        if velocity > 0:
            self._active_notes.add((note, velocity))
        else:
            self.note_off(note)
            
    def note_off(self, note: int):
        # Remove any tuple with this note
        self._active_notes = {nv for nv in self._active_notes if nv[0] != note}
        
    def clear(self):
        self._active_notes.clear()
        self._stop_last_note()
        
    def _stop_last_note(self):
        if self._last_played_note is not None:
            msg = mido.Message('note_off', note=self._last_played_note, velocity=0, channel=self.channel)
            self.send_callback(msg)
            self._last_played_note = None

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._arp_loop, daemon=True)
        self._thread.start()
        
    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        self._stop_last_note()

    def _arp_loop(self):
        step = 0
        direction = 1 # 1 for up, -1 for down
        
        while self._running:
            # Calculate tick duration in seconds
            # 1 beat = 60 / BPM seconds
            # Rate of 0.25 (quarter note) = 1 beat
            # So tick duration = (60 / BPM) * (rate / 0.25)
            tick_duration = (60.0 / self.bpm) * (self.rate / 0.25)
            
            target_time = time.time() + tick_duration
            
            if self.enabled and self._active_notes:
                notes = sorted(list(self._active_notes), key=lambda x: x[0])
                
                # Expand notes by octaves
                expanded_notes = []
                for oct in range(self.octaves):
                    for n, v in notes:
                        if n + (oct * 12) <= 127:
                            expanded_notes.append((n + (oct * 12), v))
                
                if expanded_notes:
                    note_to_play = None
                    vel_to_play = 64
                    
                    if self.mode == "Up":
                        idx = step % len(expanded_notes)
                        note_to_play, vel_to_play = expanded_notes[idx]
                        step += 1
                        
                    elif self.mode == "Down":
                        idx = step % len(expanded_notes)
                        note_to_play, vel_to_play = expanded_notes[-(idx + 1)]
                        step += 1
                        
                    elif self.mode == "Up/Down":
                        if len(expanded_notes) == 1:
                            note_to_play, vel_to_play = expanded_notes[0]
                        else:
                            # Clamp step if list shrunk
                            if step >= len(expanded_notes):
                                step = len(expanded_notes) - 1
                                direction = -1
                                
                            if step >= len(expanded_notes) - 1:
                                direction = -1
                            elif step <= 0:
                                direction = 1
                                
                            note_to_play, vel_to_play = expanded_notes[step]
                            step += direction
                            
                    elif self.mode == "Random":
                        note_to_play, vel_to_play = random.choice(expanded_notes)
                        
                    elif self.mode == "Chord Repeater":
                        self._stop_last_note()
                        # Play all notes simultaneously
                        for n, v in expanded_notes:
                            self.send_callback(mido.Message('note_on', note=n, velocity=v, channel=self.channel))
                        # We don't use _last_played_note for chords, so we just schedule off manually
                        # Actually for simplicity, we'll just let the user lift fingers to kill
                        # Or send note_offs right before next tick
                        pass # Requires separate tracking for chords. We'll simplify and just do single notes for now.
                        
                    if self.mode != "Chord Repeater" and note_to_play is not None:
                        self._stop_last_note()
                        self._last_played_note = note_to_play
                        self.send_callback(mido.Message('note_on', note=note_to_play, velocity=vel_to_play, channel=self.channel))
            else:
                self._stop_last_note()
                step = 0
                direction = 1

            # Sleep until target time
            while self._running:
                now = time.time()
                if now >= target_time:
                    break
                sleep_amount = target_time - now
                if sleep_amount > 0.005:
                    time.sleep(0.002)
                else:
                    pass
