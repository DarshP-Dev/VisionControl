"""Frame-based activity detection with an energy floor and hysteresis."""

from collections import deque

from .contracts import SAMPLE_RATE


def webrtc_detector(mode):
    import webrtcvad

    return webrtcvad.Vad(mode)


class VoiceActivity:
    def __init__(self, config, factory=webrtc_detector):
        self.config = config
        self.factory = factory
        self.reset()

    def reset(self):
        self.detector = self.factory(self.config.vad_mode)
        self.votes = deque(maxlen=self.config.vad_start_window)
        self.active = False
        self.quiet = 0

    def observe(self, frame, level):
        detected = self.detector.is_speech(frame.pcm, SAMPLE_RATE)
        vote = detected and level.rms_dbfs >= self.config.noise_floor_dbfs
        if self.active:
            self.quiet = 0 if vote else self.quiet + 1
            if self.quiet >= self.config.vad_end_frames:
                self.active = False
                self.votes.clear()
                return "speech_end"
        else:
            self.votes.append(vote)
            if sum(self.votes) >= self.config.vad_start_votes:
                self.active = True
                self.quiet = 0
                return "speech_start"
        return None
