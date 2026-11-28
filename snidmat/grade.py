"""Mild, samræmd litaleiðrétting fyrir vörumyndir 17 sorta.
Byggt á sömu röð og litaleiðréttingarkerfið: jafnvægi fyrst (hluti af litblæ
fjarlægður, mælt á hlutlausum vegg), svo eitt sameiginlegt útlit fyrir allar myndir.
Útlitið: hreinir, aðeins hlýir hvítir tónar, örlítið þéttari miðtónar, engin litaaukning.
"""
import numpy as np
from PIL import Image

TARGET_WHITE = np.array([0.965, 0.952, 0.935])  # hlýhvítur veggur, eins og spjaldið


def to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def measure(img):
    a = np.asarray(img.convert('RGB')).astype(np.float32) / 255
    lum = a @ [0.2126, 0.7152, 0.0722]
    sat = a.max(2) - a.min(2)
    # hlutlausir, bjartir fletir (veggur, borð, kassi) en ekki útbrunnið
    m = (lum > np.percentile(lum, 70)) & (lum < 0.985) & (sat < 0.10)
    if m.sum() < 500:
        m = lum > np.percentile(lum, 85)
    return a, m


def grade(img, cast_removal=0.7, strength=1.0):
    a, m = measure(img)
    lin = to_lin(a)
    ref = lin[m].mean(0)
    # jafnvægi: færa hlutlausa fleti í átt að markhvítu, aðeins að hluta (ekki allt, sbr. reglurnar)
    tgt = to_lin(TARGET_WHITE)
    gain_full = tgt / np.maximum(ref, 1e-4)
    gain_full = gain_full / gain_full.mean() * min(gain_full.mean(), 1.12)  # birta: mest +12 %
    gain = 1 + (gain_full - 1) * cast_removal
    lin = lin * gain
    out = to_srgb(lin)
    # útlit: mjúk S-kúrfa á birtu (luma), 25 % á rásir, ekkert aukið litamettun
    lum = out @ [0.2126, 0.7152, 0.0722]
    curve = lambda x: x + 0.06 * strength * np.sin(np.pi * (x - 0.5)) * (1 - np.abs(2 * x - 1)) ** 0.5
    new_lum = curve(lum)
    ratio = np.where(lum > 1e-4, new_lum / np.maximum(lum, 1e-4), 1)[..., None]
    lum_mode = np.clip(out * ratio, 0, 1)
    ch_mode = curve(out)
    out = 0.75 * lum_mode + 0.25 * ch_mode
    # svartir punktar örlítið lyftir og hlýir, hvítt ekki yfir 97 %
    out = 0.012 * np.array([1.05, 1.0, 0.92]) + out * (0.97 - 0.012)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


def stats(img):
    a, m = measure(img)
    ref = a[m].mean(0)
    lum = a @ [0.2126, 0.7152, 0.0722]
    return {'R/G': round(float(ref[0] / ref[1]), 3), 'B/G': round(float(ref[2] / ref[1]), 3),
            'birta_veggs': round(float(ref.mean()), 3), 'miðgildi_birtu': round(float(np.median(lum)), 3),
            'klippt_%': round(float((a.max(2) > 0.995).mean() * 100), 2)}
