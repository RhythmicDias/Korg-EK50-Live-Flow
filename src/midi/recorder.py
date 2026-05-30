import mido
import time

class MidiRecorder:
    def __init__(self):
        self.is_recording = False
        self.is_playing = False
        self.events = []  # List of (timestamp_in_seconds, mido.Message)
        self.start_time = 0.0
        
    def play(self, send_callback, check_stop_callback):
        self.is_playing = True
        
        # Ensure chronological order
        self.events.sort(key=lambda x: x[0])
        
        start_real_time = time.time()
        
        for timestamp, msg in self.events:
            if check_stop_callback():
                break
                
            # timestamp is the absolute time in seconds since the start of the sequence
            target_time = start_real_time + timestamp
            
            while True:
                now = time.time()
                if now >= target_time:
                    break
                if check_stop_callback():
                    break
                    
                sleep_amount = target_time - now
                if sleep_amount > 0.01:
                    time.sleep(0.005) # Sleep in small chunks to remain responsive to stop
                else:
                    # Busy wait for the last 10ms for perfect precision
                    pass
                    
            if check_stop_callback():
                break
                
            send_callback(msg)
            
        self.is_playing = False
        
    def start(self):
        self.events.clear()
        self.start_time = time.time()
        self.is_recording = True
        
    def stop(self):
        self.is_recording = False
        
    def clear(self):
        self.events.clear()
        
    def record_event(self, msg: mido.Message):
        if not self.is_recording:
            return
            
        # Ignore real-time spam messages and transport controls
        # (We don't want the keyboard's internal style engine to double-trigger during playback)
        if msg.type in ('clock', 'active_sensing', 'start', 'continue', 'stop', 'reset'):
            return
            
        # Save a copy of the message with an absolute timestamp (relative to recording start)
        self.events.append((time.time() - self.start_time, msg.copy()))

    def save_to_file(self, path: str):
        if not path.endswith(".mid"):
            path += ".mid"
            
        mid = mido.MidiFile(type=0)
        track = mido.MidiTrack()
        mid.tracks.append(track)
        
        # Hardcode 120 BPM
        tempo = 500000
        track.append(mido.MetaMessage('set_tempo', tempo=tempo, time=0))
        
        # Calculate how many ticks are in one second.
        # ticks_per_beat * (1_000_000 / tempo)
        ticks_per_second = mid.ticks_per_beat * (1000000.0 / tempo)
        
        # Ensure chronological order
        self.events.sort(key=lambda x: x[0])
        
        last_tick = 0
        for timestamp, msg in self.events:
            absolute_tick = int(timestamp * ticks_per_second)
            delta_tick = absolute_tick - last_tick
            
            # The message we saved is a copy, so we can modify its time safely
            msg.time = max(0, delta_tick)
            track.append(msg)
            
            last_tick = absolute_tick
            
        mid.save(path)

    def load_from_file(self, path: str):
        self.events.clear()
        mid = mido.MidiFile(path)
        
        # When iterating over a mido.MidiFile, msg.time is the delta time in seconds
        current_time = 0.0
        for msg in mid:
            current_time += msg.time
            if not msg.is_meta:
                self.events.append((current_time, msg.copy()))
                
        self.events.sort(key=lambda x: x[0])
