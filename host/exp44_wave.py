"""SF7, 125 kHz up-chirp at 4 MSa/s for the HackRF (shared by exp44 and later)."""
import numpy as np
F0 = 916e6; FT = 4e6; n = int(FT * 1.024e-3); t = np.arange(n) / FT; up = np.exp(2j * np.pi * (-62.5e3 * t + 125e3 / 1.024e-3 * t * t / 2))
