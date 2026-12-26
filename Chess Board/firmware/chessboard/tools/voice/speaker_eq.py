"""What make_voice_pack.py needs to know about the board's speaker, the KELIKING
KLJ-01304T-08R07W (13 x 13 x 4 mm, 8 ohm, 0.7 W), and about the board's default
sound, to set the voice pack's level. The pack itself has no tone tuning: the
board's equaliser does that (components/core/eq.c, set from the web app).

The datasheet's response (rev 3.1, p. 3) against its level at 1-2 kHz: -30 dB at
300 Hz, -15 dB at 500 Hz, a bump of +4 dB at 900 Hz, then a hole of -13 dB from
3.5 to 4.5 kHz, where the consonants are.
"""
import numpy as np
from scipy.signal import butter, fftconvolve, firwin2, sosfilt

# dB SPL, sampled from the datasheet's plot (100 Hz to 8 kHz, the pack's top at 16 kHz)
CURVE = [(100, 45.1), (150, 55.6), (200, 59.8), (250, 60.7), (300, 63.3), (350, 69.1), (400, 71.8), (450, 76.0),
         (500, 78.0), (600, 83.3), (700, 89.0), (800, 95.5), (900, 97.3), (1000, 96.1), (1100, 94.0), (1200, 92.8),
         (1400, 92.5), (1600, 93.2), (1800, 92.8), (2000, 93.1), (2200, 92.5), (2500, 90.3), (2800, 86.1),
         (3000, 84.6), (3200, 82.7), (3500, 78.8), (3800, 79.8), (4000, 80.4), (4200, 79.9), (4500, 79.6),
         (5000, 81.8), (5500, 86.0), (6000, 87.2), (6500, 87.2), (7000, 87.0), (7500, 92.1), (8000, 96.1)]
REF_DB = 93.0                     # its level from 1.2 to 2 kHz

# eq_default() in components/core/eq.c
DEFAULT_HP_HZ, DEFAULT_LP_HZ = 400, 7500
DEFAULT_PEAKS = ((900, -2.0, 1.4), (3900, 4.0, 1.1))      # (Hz, dB, Q)

# How loud speech should be heard with the default sound at volume 100: the power
# after the speaker's curve and the ear's A weighting, in full-scale units. It is
# the level of the version the user picked by ear (2026-12-26).
TARGET_HEARD = 0.0084

NOISE_DIP = (3900, -6.0, 1.1)     # the ADPCM encoder may put more of its noise into the hole
CEILING = 0.89                    # peaks as stored: ADPCM overshoots a little


def speaker_db(f):
    """The speaker's response in dB against its 1-2 kHz level (flat beyond the curve's ends)."""
    hz, db = np.array([p[0] for p in CURVE], float), np.array([p[1] for p in CURVE], float)
    return np.interp(np.log(np.maximum(f, 1.0)), np.log(hz), db) - REF_DB


def _peaking(f0, gain_db, q, fs):
    """RBJ peaking biquad as one second-order section."""
    a = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / fs
    al = np.sin(w) / (2 * q)
    b = np.array([1 + al * a, -2 * np.cos(w), 1 - al * a])
    den = np.array([1 + al / a, -2 * np.cos(w), 1 - al / a])
    return np.concatenate([b / den[0], den / den[0]])


def default_eq(x, fs):
    """What the board does to the speech until it is set otherwise."""
    sos = [butter(4, DEFAULT_HP_HZ, "highpass", fs=fs, output="sos")]
    sos += [_peaking(f, g, q, fs) for f, g, q in DEFAULT_PEAKS if f < 0.45 * fs]
    if DEFAULT_LP_HZ < 0.48 * fs:
        sos.append(butter(4, DEFAULT_LP_HZ, "lowpass", fs=fs, output="sos"))
    return sosfilt(np.vstack(sos), x)


def heard(y, fs):
    """Power as heard: through the speaker's curve, weighted as the ear does."""
    f = np.linspace(0, fs / 2, 512)
    speaker = firwin2(1023, f, 10 ** (np.clip(speaker_db(f), -60, 20) / 20), fs=fs)
    ra = 12194 ** 2 * f ** 4 / ((f ** 2 + 20.6 ** 2) * np.sqrt((f ** 2 + 107.7 ** 2) * (f ** 2 + 737.9 ** 2))
                                * (f ** 2 + 12194 ** 2))
    a_weight = firwin2(1023, f, ra * 10 ** (2.0 / 20), fs=fs)
    return float(np.mean(fftconvolve(fftconvolve(y, speaker), a_weight) ** 2))


def noise_weight(fs):
    """b0 b1 b2 a1 a2 of the biquad the encoder weighs its error with."""
    s = _peaking(NOISE_DIP[0], NOISE_DIP[1], NOISE_DIP[2], fs)
    return [s[0], s[1], s[2], s[4], s[5]]


def limit(y, fs, ceiling=CEILING, release_db_s=150.0):
    """Look-ahead peak limiter: turns the level down around a peak instead of
    bending the waveform."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    look = max(2, int(fs * 0.0015))
    need = 20 * np.log10(np.minimum(1.0, ceiling / np.maximum(np.abs(y), 1e-9)))
    g = minimum_filter1d(need, 2 * look + 1)                      # start early
    slope = release_db_s / fs * np.arange(len(g))
    g = np.minimum(0.0, np.minimum.accumulate(g - slope) + slope)  # recover slowly
    g = uniform_filter1d(g, look)                                  # no steps
    return np.clip(y * 10 ** (g / 20), -ceiling, ceiling)
