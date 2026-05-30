# Project Architecture & Roadmap

Korg EK50 Live Flow is built to overcome the restrictive routing limitations found in mid-range arranger keyboards, providing advanced features normally reserved for professional flagship hardware.

## Architecture

The application is written purely in Python and relies heavily on two primary libraries:
1. **PyQt6**: For a highly responsive, modern desktop GUI, relying on QThreads and Signals to safely separate the UI loop from high-speed incoming hardware data.
2. **Mido / python-rtmidi**: For hyper-low-latency bidirectional MIDI communication.

### Core Modules (`src/`)
- `main.py`: Application entry point and Qt setup.
- `ui/`: Contains all visual components, heavily styled via Qt stylesheets. `main_window.py` acts as the central hub connecting UI signals to background threads.
- `midi/`: Contains all hardware-level logic.
  - `connection.py`: Threaded MIDI listening and port management.
  - `arpeggiator.py`: Multi-threaded timing engine for generating arpeggio sequences.
  - `chord_analyzer.py`: Interval-based chord recognition.
  - `recorder.py`: Event-timestamping logic for saving accurate `.mid` files.
- `storage/`: Handles the local `sounds.json` database and user preset serialization.

## Roadmap
- [x] Bidirectional MIDI mapping for Korg EK-50.
- [x] Live Performance recorder (ignoring SysEx spam).
- [x] Arpeggiator & Real-time Chord Visualizer.
- [ ] 4-Way Smart Keyboard Splitter.
- [ ] Pedal Macro Remapper.
- [ ] VST Hosting / Audio Routing integration.
