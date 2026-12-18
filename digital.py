#!/usr/bin/env python3
"""Post-process a Cadence transient export of the delta-sigma comparator output.

Pipeline: CSV (time, comparator-output voltage) -> one bit per clock -> +-1 stream
          -> SNDR from FFT (0..20 kHz) -> sinc^3 filter + decimate by 64 -> plots.

Usage (the CSV is the only required argument; --n and --skip are chosen automatically)
  DC input test (prints the ones density and the input estimate, no plots):
      python3 digital.py out.csv --dc
  Sine input test (prints tone, SNDR, digital output words; opens a figure with 3 stacked graphs):
      python3 digital.py out.csv
  Same, and also compare against your known input amplitude (peak, volts):
      python3 digital.py out.csv --amp 0.25
  Also show the spectrum that the SNDR is computed from (optional):
      python3 digital.py out.csv --spectrum

Options you may want
  --amp A     input peak amplitude in volts. Only used to draw the dashed "ideal input"
              on the plots and to print it next to the measured peak. It does not
              affect the SNDR.
  --n, --skip override the automatic number of cycles analyzed / start-up cycles dropped.
  --vref V    DAC reference (default 0.32); must match the DAC's vref in Cadence.
  --bits B    word length used when printing integer output codes (default 12).
  --frac F    where in each clock cycle to read the bit (default 0.5).

A sine run needs a whole number of input periods in the analyzed window:
  f_in = K * fS / N   (for example K=7, N=4096 -> 8.75 kHz, simulate 812.5 us).
"""
import argparse
import re
import numpy as np


def load_csv(path, tcol, vcol):
    """Read two numeric columns (comma, semicolon or whitespace separated), ignoring header lines."""
    rows = []
    with open(path) as f:
        for line in f:
            parts = [p for p in re.split(r"[,;\s]+", line.strip()) if p]
            try:
                rows.append((float(parts[tcol]), float(parts[vcol])))
            except (ValueError, IndexError):
                continue
    if not rows:
        raise SystemExit("No numeric rows found. Check --tcol/--vcol and the file format.")
    a = np.array(rows)
    order = np.argsort(a[:, 0])
    return a[order, 0], a[order, 1]


def sample_bits(t, v, fs, vdd, t0, skip, n, frac):
    """One bit per clock: sample the output at t0 + (k + frac) * T."""
    T = 1.0 / fs
    k = np.arange(skip, skip + n)
    ts = t0 + (k + frac) * T
    if ts[-1] > t[-1]:
        raise SystemExit(f"CSV ends at {t[-1]*1e6:.1f} us but {ts[-1]*1e6:.1f} us is needed. "
                         f"Lower --n/--skip or simulate longer.")
    vs = np.interp(ts, t, v)
    bits = (vs > vdd / 2).astype(int)
    undecided = np.mean((vs > 0.2 * vdd) & (vs < 0.8 * vdd))
    return bits, undecided


def sndr_fft(y, fs, fb, fin=None):
    n = len(y)
    w = np.hanning(n + 1)[:-1]
    P = np.abs(np.fft.rfft((y - np.sum(w * y) / np.sum(w)) * w)) ** 2
    df = fs / n
    band = int(fb / df)
    kin = int(round(fin / df)) if fin else 1 + int(np.argmax(P[1:band + 1]))
    sig = [b for b in range(kin - 3, kin + 4) if 1 <= b <= band]
    ps = P[sig].sum()
    pn = P[1:band + 1].sum() - ps
    nnoise = band - len(sig)
    if nnoise < 6:
        print(f"WARNING: only {nnoise} noise bins in 0..{fb/1e3:.0f} kHz (bin width {df/1e3:.2f} kHz). "
              f"SNDR not meaningful: simulate at least 4096 cycles (812.5 us).")
        return float("nan"), kin * df, P
    return 10 * np.log10(ps / pn), kin * df, P


def sinc3_filter(y, m=64):
    """Digital filter block: three cascaded length-m moving averages, output still at fS."""
    h = np.ones(m) / m
    out = y
    for _ in range(3):
        out = np.convolve(out, h)[: len(y)]
    return out


def sinc3_decimate(y, m=64):
    h = np.ones(m) / m
    out = y
    for _ in range(3):
        out = np.convolve(out, h)[: len(y)]
    return out[3 * m - 1::m]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--tcol", type=int, default=0, help="time column index")
    ap.add_argument("--vcol", type=int, default=1, help="comparator-output column index")
    ap.add_argument("--fs", type=float, default=5.12e6)
    ap.add_argument("--fb", type=float, default=20e3)
    ap.add_argument("--vdd", type=float, default=2.4)
    ap.add_argument("--vref", type=float, default=0.32)
    ap.add_argument("--t0", type=float, default=0.0, help="time of the first phi1 rising edge")
    ap.add_argument("--skip", type=int, default=None,
                    help="start-up cycles to discard (default: auto, 10%% of the run, at most 64)")
    ap.add_argument("--n", type=int, default=None,
                    help="cycles to analyze (default: auto, all available for --dc, "
                         "largest power of two for a sine run)")
    ap.add_argument("--frac", type=float, default=0.5,
                    help="where in each clock cycle to sample (0..1); pick a time the bit is stable")
    ap.add_argument("--fin", type=float, default=None, help="input frequency (auto-detected if omitted)")
    ap.add_argument("--amp", type=float, default=None, help="differential input peak amplitude, volts")
    ap.add_argument("--bits", type=int, default=12, help="word length used to print integer output codes")
    ap.add_argument("--spectrum", action="store_true", help="also open the spectrum plot used for the SNDR")
    ap.add_argument("--dc", action="store_true", help="DC test: report ones density and input estimate")
    ap.add_argument("--out", default="modulator_results.png")
    a = ap.parse_args()

    t, v = load_csv(a.csv, a.tcol, a.vcol)
    total = int((t[-1] - a.t0) * a.fs + 1e-6)          # complete clock cycles in the file
    if a.n is None and not a.dc:                      # sine run: biggest power of two that fits,
        a.n = 2 ** int(np.log2(max(total - 16, 1)))   # keeping at least 16 start-up cycles
        if a.skip is None:
            a.skip = total - a.n
    if a.skip is None:
        a.skip = min(64, total // 10)
    if a.n is None:
        a.n = total - a.skip
    print(f"file holds {total} cycles; skipping {a.skip}, analyzing {a.n}")
    bits, und = sample_bits(t, v, a.fs, a.vdd, a.t0, a.skip, a.n, a.frac)
    y = 2 * bits - 1
    p = bits.mean()
    print(f"cycles analyzed          : {len(bits)}")
    print(f"samples near a transition: {und*100:.1f}%  (should be ~0; if not, change --frac)")
    print(f"fraction of ones         : {p*100:.2f}%")
    print(f"input estimate Vref*(2p-1): {a.vref*(2*p-1)*1000:+.2f} mV")
    if a.dc:
        return

    snr, fin, P = sndr_fft(y, a.fs, a.fb, a.fin)
    print(f"input tone found at      : {fin/1e3:.3f} kHz")
    print(f"SNDR (0..{a.fb/1e3:.0f} kHz)        : {snr:.1f} dB")

    M = 64
    T = 1 / a.fs
    filt = sinc3_filter(y.astype(float), M) * a.vref          # block 1: digital filter, still at fS
    warm = 3 * M                                              # filter start-up, discarded
    idx = np.arange(warm, len(y), M)                          # block 2: decimator, keep 1 of 64
    d = filt[idx]
    codes = np.round(d / a.vref * 2 ** (a.bits - 1)).astype(int)
    print(f"decimated samples        : {len(d)} at {a.fs/M/1e3:.0f} kHz, peak {np.abs(d).max()*1000:.0f} mV"
          + (f" (input peak {a.amp*1000:.0f} mV)" if a.amp else ""))
    if np.isfinite(snr):
        print(f"effective resolution     : {(snr - 1.76) / 6.02:.1f} bits (ENOB = (SNDR-1.76)/6.02)")
    k = min(12, len(d))
    print(f"first {k} digital outputs  (mV)  : " + " ".join(f"{v*1e3:+.0f}" for v in d[:k]))
    print(f"first {k} digital outputs (code) : " + " ".join(f"{c:+d}" for c in codes[:k])
          + f"   [{a.bits}-bit, full scale = +/-{2**(a.bits-1)}]")

    import matplotlib
    # (no Agg backend: the plot opens in a window instead of being saved)
    import matplotlib.pyplot as plt

    span = int(2 * a.fs / fin) if fin > 0 else 1200              # show about two input periods
    span = max(64, min(span, len(y) - warm))
    lo, hi = warm, warm + span
    tabs = (a.skip + np.arange(len(y)) + a.frac) * T * 1e6       # simulation time in us
    dsel = idx[(idx >= lo) & (idx < hi)]
    ref = a.amp * np.sin(2 * np.pi * fin * tabs * 1e-6) * 1e3 if (a.amp and fin > 0) else None

    fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    ax[0].step(tabs[lo:hi], y[lo:hi], where="mid", lw=0.6)
    ax[0].set(title="1) Modulator output: 1-bit stream at 5.12 MHz (+1 = +Vref, -1 = -Vref)", ylabel="bit")
    ax[1].plot(tabs[lo:hi], filt[lo:hi] * 1e3, lw=1.2, label="filter output")
    ax[1].set(title="2) After digital filter (sinc3): still 5.12 MHz, delayed by the filter", ylabel="mV")
    ax[2].stem(tabs[dsel], filt[dsel] * 1e3, basefmt=" ")
    ax[2].set(title="3) After decimator (1 of every 64): ADC output words, one per 12.5 us",
              ylabel="mV", xlabel="time (us)")
    for k in (1, 2):
        ax[k].axhline(0, color="gray", lw=0.5)
        if ref is not None:
            ax[k].plot(tabs[lo:hi], ref[lo:hi], "--", color="orange", lw=1, label="ideal input")
    if ref is not None:
        ax[1].legend(loc="upper right")
    fig.suptitle(f"SNDR = {snr:.1f} dB  (spec >= 60 dB)" if np.isfinite(snr)
                 else "SNDR needs a longer run (>= 4096 cycles, 812.5 us)")
    plt.tight_layout()
    # plt.savefig(a.out, dpi=120)      # uncomment to save the figure as a PNG
    # print(f"saved {a.out}")

    if a.spectrum:                                               # optional: the FFT behind the SNDR
        f = np.fft.rfftfreq(len(y), 1 / a.fs)
        fs_, axs = plt.subplots(figsize=(8, 4))
        axs.semilogx(f[1:], 10 * np.log10(P[1:] / P.max()))
        axs.axvline(a.fb, color="r", ls="--", label="20 kHz band edge")
        axs.set(title=f"Bitstream spectrum (SNDR = {snr:.1f} dB)", xlabel="Hz", ylabel="dB (0 dB = tone)")
        axs.legend()
        fs_.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
