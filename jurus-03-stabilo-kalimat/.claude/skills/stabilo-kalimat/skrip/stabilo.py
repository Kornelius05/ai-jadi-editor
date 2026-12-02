#!/usr/bin/env python3
"""Stabilo kalimat kunci di screenshot artikel.

Kliping artikel muncul, kamera mendorong pelan, garis stabilo kuning tergambar
kiri ke kanan menyapu kalimat pilihan (baris demi baris), dengan bunyi spidol.
Panduan lengkap: SKILL.md di folder skill ini.

Perintah:
  python3 stabilo.py cek                          # cek prasyarat
  python3 stabilo.py baca                         # OCR semua screenshot, daftar kalimat bernomor
  python3 stabilo.py buat                         # render dari hasil/pilihan.json
  python3 stabilo.py buat --pilih 01-a.png=3      # atau pilih langsung (nomor kalimat, boleh 2,3)
"""
import argparse, json, math, re, shutil, subprocess, sys, time, wave, difflib, unicodedata
from pathlib import Path

SKRIP = Path(__file__).resolve().parent
EKS = {'.png', '.jpg', '.jpeg', '.webp'}
EKS_VIDEO = {'.mp4', '.mov', '.m4v', '.webm'}

BAWAAN = {
    "folder_screenshot": "screenshot",
    "folder_latar": "latar",
    "ukuran": [1080, 1920],
    "fps": 30,
    "latar": "#0F1012",
    "stabilo": "#FFE14D",
    "lebar_kartu": 1000,
    "tinggi_kartu_maks": 1300,
    "pusat_y": 900,
    "sudut_kartu": 18,
    "bayangan": True,
    "masuk_dtk": 0.30,
    "mulai_stabilo_dtk": 0.55,
    "kecepatan_px_dtk": 1500,
    "min_baris_dtk": 0.22,
    "jeda_baris_dtk": 0.05,
    "tahan_dtk": 1.2,
    "dorong_akhir": 1.10,
    "redup": 0.15,
    "varian": "datar",
    "bunyi": True,
    "gabung": True,
    "tinggi_huruf_min_px": 16,
    "maks_baris": 4,
    "batas_buram": 0.80,
}
SINGKATAN = {'dll.', 'dsb.', 'dst.', 'dkk.', 'no.', 'rp.', 'dr.', 'jl.', 'tel.', 'hlm.', 'yth.', 'a.n.', 'u.p.', 'mis.', 'tsb.'}


def log(*a):
    print(*a, flush=True)


def peringatan(msg):
    print('[PERINGATAN] ' + msg, flush=True)


def gagal(msg):
    print('[GAGAL] ' + msg, flush=True)
    sys.exit(1)


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def akar():
    return Path.cwd()


def baca_gaya(root):
    g = dict(BAWAAN)
    p = root / 'gaya.json'
    if p.exists():
        try:
            for k, v in json.loads(p.read_text()).items():
                if not k.startswith('_'):
                    g[k] = v
        except Exception as e:
            peringatan(f'gaya.json tidak terbaca ({e}); pakai bawaan')
    return g


def impor():
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        return np, Image, ImageDraw, ImageFilter
    except ImportError:
        gagal('paket numpy/pillow belum ada. Jalankan: python3 stabilo.py cek')


# ---------------------------------------------------------------- cek
def perintah_cek(_a):
    ok = True
    log(f'Python {sys.version.split()[0]}')
    if sys.version_info < (3, 9):
        log('  [X] butuh Python 3.9 ke atas'); ok = False
    for m in ('numpy', 'PIL'):
        try:
            __import__(m); log(f'  [OK] {m}')
        except ImportError:
            log(f'  [X] {m} belum terpasang (pip install numpy pillow)'); ok = False
    if shutil.which('ffmpeg'):
        log('  [OK] ffmpeg')
    else:
        log('  [X] ffmpeg belum terpasang'); ok = False
    if sys.platform != 'darwin' or not shutil.which('osascript'):
        log('  [X] skill ini butuh macOS (OCR bawaan Mac)'); ok = False
    else:
        log('  [OK] macOS + OCR bawaan')
    log('SIAP' if ok else 'BELUM SIAP: pasang yang bertanda [X] (minta izin pengguna dulu)')
    sys.exit(0 if ok else 1)


# ---------------------------------------------------------------- OCR + kalimat
def daftar_gambar(root, g):
    d = root / g['folder_screenshot']
    if not d.is_dir():
        gagal(f'folder {d.name}/ tidak ada')
    f = sorted(p for p in d.iterdir() if p.suffix.lower() in EKS and not p.name.startswith('.'))
    if not f:
        gagal(f'tidak ada screenshot di {d.name}/')
    return f


def ocr(paths):
    js = SKRIP / 'ocr_mac.js'
    r = subprocess.run(['osascript', '-l', 'JavaScript', str(js)] + [str(p) for p in paths],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        gagal('OCR gagal: ' + r.stderr.strip()[:300])
    return json.loads(r.stdout)


def norm(s):
    s = unicodedata.normalize('NFKC', s).lower()
    s = s.replace('“', '"').replace('”', '"').replace('’', "'").replace('‘', "'")
    return re.sub(r'[^0-9a-z]+', ' ', s).strip()


def susun_baris(entri, W, H, gray, np):
    """Kelompokkan hasil OCR jadi baris visual (atas ke bawah), kata urut kiri-kanan, ukur tinta."""
    obs = []
    for b in entri.get('baris') or []:
        x, y, w, h = b['kotak']
        bx0, bx1, by0, by1 = x * W, (x + w) * W, (1 - (y + h)) * H, (1 - y) * H
        kata = []
        n = max(1, len(b['teks']))
        for k in b['kata']:
            if k['kotak']:
                kx, ky, kw, kh = k['kotak']
                kx0, kx1 = kx * W, (kx + kw) * W
            else:  # cadangan: bagi rata menurut posisi huruf
                kx0 = bx0 + (bx1 - bx0) * k['awal'] / n
                kx1 = bx0 + (bx1 - bx0) * (k['awal'] + len(k['t'])) / n
            kata.append({'t': k['t'], 'x0': kx0, 'x1': kx1})
        obs.append({'y0': by0, 'y1': by1, 'x0': bx0, 'x1': bx1, 'kata': kata, 'teks': b['teks']})
    obs.sort(key=lambda o: (o['y0'] + o['y1']) / 2)
    baris = []
    for o in obs:
        if baris:
            l = baris[-1]
            tumpang = min(l['y1'], o['y1']) - max(l['y0'], o['y0'])
            if tumpang > 0.5 * min(l['y1'] - l['y0'], o['y1'] - o['y0']):
                l['y0'], l['y1'] = min(l['y0'], o['y0']), max(l['y1'], o['y1'])
                l['x0'], l['x1'] = min(l['x0'], o['x0']), max(l['x1'], o['x1'])
                l['kata'] += o['kata']
                continue
        baris.append(dict(o))
    tinta = gray < 150
    for l in baris:
        l['kata'].sort(key=lambda k: k['x0'])
        y0, y1 = max(0, int(l['y0']) - 2), min(H, int(math.ceil(l['y1'])) + 2)
        for k in l['kata']:
            a, b = max(0, int(k['x0']) - 2), min(W, int(math.ceil(k['x1'])) + 2)
            kol = np.where(tinta[y0:y1, a:b].any(axis=0))[0]
            if kol.size:
                k['ix0'], k['ix1'] = a + int(kol[0]), a + int(kol[-1]) + 1
            else:
                k['ix0'], k['ix1'] = int(k['x0']), int(math.ceil(k['x1']))
        a, b = max(0, int(l['x0'])), min(W, int(math.ceil(l['x1'])))
        brs = np.where(tinta[y0:y1, a:b].sum(axis=1) >= 1)[0]
        if brs.size:
            l['iy0'], l['iy1'] = y0 + int(brs[0]), y0 + int(brs[-1]) + 1
        else:
            l['iy0'], l['iy1'] = int(l['y0']), int(math.ceil(l['y1']))
    return baris


def ukur_buram(gray, baris, np):
    """Porsi piksel abu-abu (tepi lembek) terhadap piksel tinta di pita baris. Tajam ±0,3–0,6; buram >0,8."""
    tengah = gelap = 0
    for l in baris:
        p = gray[l['iy0']:l['iy1'], int(l['x0']):int(math.ceil(l['x1']))]
        tengah += int(((p >= 90) & (p <= 200)).sum())
        gelap += int((p < 90).sum())
    if tengah + gelap == 0:
        return 1.0
    return tengah / (tengah + gelap)


def pecah_kalimat(baris):
    token = []
    for i, l in enumerate(baris):
        for j, k in enumerate(l['kata']):
            token.append((i, j, k['t']))
    kal, cur = [], []
    for n, tk in enumerate(token):
        cur.append(tk)
        t = tk[2]
        akhir = re.search(r'[.!?]["”’)\]]*$', t) is not None and t.lower() not in SINGKATAN
        if akhir and n + 1 < len(token):
            nx = token[n + 1][2]
            akhir = re.match(r'["“‘(\[]?[A-Z0-9]', nx) is not None
        if akhir or n + 1 == len(token):
            kal.append(cur); cur = []
    return kal


def analisis(root, g, np, Image, paths):
    hasil = []
    data = ocr(paths)
    for p, e in zip(paths, data):
        im = Image.open(p).convert('RGB')
        W, H = im.size
        gray = np.asarray(im.convert('L'))
        baris = susun_baris(e, W, H, gray, np)
        item = {'berkas': p.name, 'path': str(p), 'ukuran': [W, H], 'baris': baris, 'tolak': None}
        if not baris:
            item['tolak'] = 'teks tidak terbaca'
        else:
            th = sorted(l['iy1'] - l['iy0'] for l in baris)[len(baris) // 2]
            item['tinggi_huruf_px'] = th
            item['buram'] = round(ukur_buram(gray, baris, np), 3)
            if th < g['tinggi_huruf_min_px']:
                item['tolak'] = f'huruf terlalu kecil ({th} px, minimal {g["tinggi_huruf_min_px"]})'
            elif item['buram'] > g['batas_buram']:
                item['tolak'] = f'screenshot buram (skor {item["buram"]}, batas {g["batas_buram"]})'
        item['kalimat'] = []
        for kal in pecah_kalimat(baris):
            teks = ' '.join(t for _, _, t in kal)
            item['kalimat'].append({'teks': teks, 'token': [[i, j] for i, j, _ in kal],
                                    'baris': sorted({i for i, _, _ in kal})})
        hasil.append(item)
    return hasil


def perintah_baca(a):
    np, Image, _, _ = impor()
    root = akar(); g = baca_gaya(root)
    paths = daftar_gambar(root, g)
    t0 = time.time()
    data = analisis(root, g, np, Image, paths)
    out = root / 'hasil' / 'log'
    (out / 'teks').mkdir(parents=True, exist_ok=True)
    for it in data:
        baris_teks = [' '.join(k['t'] for k in l['kata']) for l in it['baris']]
        isi = [f'== {it["berkas"]} ({len(it["baris"])} baris)' + (f'  DITOLAK: {it["tolak"]}' if it['tolak'] else '')]
        for n, k in enumerate(it['kalimat'], 1):
            b = k['baris']
            isi.append(f'[{n}] (baris {b[0] + 1}' + (f'–{b[-1] + 1}' if len(b) > 1 else '') + f') {k["teks"]}')
        (out / 'teks' / (Path(it['berkas']).stem + '.txt')).write_text('\n'.join(isi) + '\n' + '\n'.join(
            f'  baris {i + 1}: {t}' for i, t in enumerate(baris_teks)) + '\n')
        log('\n'.join(isi))
    (out / 'analisis.json').write_text(json.dumps(data, ensure_ascii=False, indent=1))
    log(f'\nSelesai baca {len(data)} screenshot ({time.time() - t0:.1f} dtk). Daftar kalimat: hasil/log/teks/.')
    log('Langkah berikut: tulis hasil/pilihan.json, mis. {"01-a.png": [3], "02-b.png": "teks kalimat persis"}, lalu jalankan: python3 stabilo.py buat')


# ---------------------------------------------------------------- render
def ease_out(u):
    u = min(1.0, max(0.0, u)); return 1 - (1 - u) ** 3


def ease_io(u):
    u = min(1.0, max(0.0, u)); return 0.5 - 0.5 * math.cos(math.pi * u)


def pilih_token(item, pil):
    """pil = list nomor kalimat (1..n) atau teks persis/potongan kalimat."""
    if isinstance(pil, int):
        pil = [pil]
    if isinstance(pil, list):
        tok = []
        for n in pil:
            if not 1 <= int(n) <= len(item['kalimat']):
                return None, f'nomor kalimat {n} tidak ada (ada {len(item["kalimat"])})'
            tok += item['kalimat'][int(n) - 1]['token']
        return tok, None
    target = norm(str(pil))
    tokens = [(i, j, norm(item['baris'][i]['kata'][j]['t'])) for i in range(len(item['baris']))
              for j in range(len(item['baris'][i]['kata']))]
    n = len(target.split())
    best, br = None, 0.0
    for s in range(len(tokens)):
        for L in range(max(1, n - 3), n + 4):
            w = tokens[s:s + L]
            if len(w) < L:
                break
            r = difflib.SequenceMatcher(None, ' '.join(t for _, _, t in w), target).ratio()
            if r > br:
                br, best = r, w
    if br < 0.85:
        return None, f'teks "{pil}" tidak ketemu (kemiripan terbaik {br:.2f})'
    return [[i, j] for i, j, _ in best], None


def rencana_coret(item, tok, g):
    """Kotak stabilo per baris (piksel sumber)."""
    per = {}
    for i, j in tok:
        per.setdefault(i, []).append(j)
    B = item['baris']
    W, H = item['ukuran']
    kotak = []
    for i in sorted(per):
        l = B[i]
        js = sorted(per[i])
        x0, x1 = l['kata'][js[0]]['ix0'], l['kata'][js[-1]]['ix1']
        h = l['iy1'] - l['iy0']
        px = 0.14 * h
        top, bot = l['iy0'] - 0.10 * h, l['iy1'] + 0.08 * h
        if i > 0:
            top = max(top, B[i - 1]['iy1'] + 2)
        if i + 1 < len(B):
            bot = min(bot, B[i + 1]['iy0'] - 2)
        kotak.append({'baris': i, 'x0': max(0, x0 - px), 'x1': min(W, x1 + px), 'y0': max(0, top), 'y1': min(H, bot),
                      'ix0': x0, 'ix1': x1, 'iy0': l['iy0'], 'iy1': l['iy1']})
    return kotak


def topeng_garis(w, h, np, seed):
    """Topeng stabilo organik: ujung membulat, tepi atas/bawah sedikit bergelombang, serat horizontal halus."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    gel_atas = np.convolve(rng.normal(0, 1, w + 40), np.ones(40) / 40, 'same')[20:20 + w] * 0.9
    gel_bawah = np.convolve(rng.normal(0, 1, w + 40), np.ones(40) / 40, 'same')[20:20 + w] * 0.9
    a = np.clip(np.minimum(yy - gel_atas[None, :] + 1.0, (h - 1) - yy + gel_bawah[None, :] + 1.0), 0, 1)
    r = h * 0.35
    kiri = np.clip(r - np.hypot(np.maximum(r - xx, 0), np.maximum(np.abs(yy - h / 2) - (h / 2 - r), 0)) + 1, 0, 1)
    kanan = np.clip(r - np.hypot(np.maximum(xx - (w - 1 - r), 0), np.maximum(np.abs(yy - h / 2) - (h / 2 - r), 0)) + 1, 0, 1)
    a = a * np.where(xx < r, kiri, 1) * np.where(xx > w - 1 - r, kanan, 1)
    serat = 1 - 0.07 * np.clip(np.convolve(rng.random(h), np.ones(3) / 3, 'same'), 0, 1)[:, None]
    return (a * serat * 0.97).astype(np.float32)


def bunyi_spidol(jadwal, total, path, np, sr=48000):
    """Bunyi gesekan spidol buatan sendiri (derau tersaring), satu sapuan per baris."""
    n = int(total * sr) + 1
    out = np.zeros(n, np.float32)
    rng = np.random.default_rng(7)
    for (t0, dur) in jadwal:
        m = int(dur * sr) + int(0.06 * sr)
        x = rng.normal(0, 1, m).astype(np.float32)
        F = np.fft.rfft(x)
        f = np.fft.rfftfreq(m, 1 / sr)
        F *= np.exp(-((np.log(np.maximum(f, 1)) - math.log(4200)) ** 2) / (2 * 0.45 ** 2))
        x = np.fft.irfft(F, m).astype(np.float32)
        x /= (np.abs(x).max() + 1e-9)
        t = np.arange(m) / sr
        env = np.minimum(1, t / 0.015) * np.clip((dur + 0.05 - t) / 0.05, 0, 1)
        env *= 0.75 + 0.25 * np.sin(2 * math.pi * 23 * t + rng.random() * 6)
        seg = x * env * 0.22
        i0 = int(t0 * sr)
        out[i0:i0 + m] += seg[:max(0, min(m, n - i0))]
        k = int(0.012 * sr)
        klik = rng.normal(0, 1, k).astype(np.float32) * np.exp(-np.arange(k) / (0.002 * sr)) * 0.12
        out[i0:i0 + k] += klik[:max(0, min(k, n - i0))]
    out = np.clip(out, -0.95, 0.95)
    pcm = (out * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


def sumber_latar(root, g, W, H, fps, total):
    d = root / g['folder_latar']
    if not d.is_dir():
        return None, None
    f = sorted(p for p in d.iterdir() if p.suffix.lower() in EKS | EKS_VIDEO and not p.name.startswith('.'))
    if not f:
        return None, None
    p = f[0]
    vf = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}'
    if p.suffix.lower() in EKS:
        return 'gambar', p
    cmd = ['ffmpeg', '-v', 'error', '-stream_loop', '-1', '-i', str(p), '-t', f'{total + 0.5:.3f}', '-vf', vf,
           '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    return 'video', subprocess.Popen(cmd, stdout=subprocess.PIPE)


VARIAN = ['datar', 'miring-kiri', 'miring-kanan', 'lampu', 'angkat']


def koef_perspektif(dst, src, np):
    """Koefisien PIL PERSPECTIVE: titik keluaran (dst) -> titik masukan (src)."""
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -x * u, -y * u]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -x * v, -y * v]); B.append(v)
    return tuple(np.linalg.solve(np.array(A, float), np.array(B, float)))


def lintasan_ujung(garis, jadwal, cw, hx, hy, nbgn, fps, np):
    """Jalur ujung stabilo per bingkai (koordinat kartu), dihaluskan: dipakai lampu & kamera."""
    if not garis:
        return [(hx, hy)] * nbgn
    t_akhir = jadwal[-1][0] + jadwal[-1][1]
    g0 = garis[0]
    pts = []
    for f in range(nbgn):
        tt = f / fps
        if tt < jadwal[0][0]:
            u = ease_io(tt / max(1e-6, jadwal[0][0]))
            x, y = -0.25 * cw + (g0['x0'] + 0.25 * cw) * u, (g0['y0'] + g0['y1']) / 2
        else:
            x, y = g0['x0'], (g0['y0'] + g0['y1']) / 2
            for gl, (t0, dur) in zip(garis, jadwal):
                if tt >= t0:
                    p = ease_io((tt - t0) / dur)
                    x, y = gl['x0'] + p * (gl['x1'] - gl['x0']), (gl['y0'] + gl['y1']) / 2
            if tt > t_akhir:
                u = ease_io((tt - t_akhir) / 0.6)
                x, y = x + (hx - x) * u, y + (hy - y) * u
        pts.append((x, y))
    a = np.array(pts, np.float64)
    s = 6.0
    ker = np.exp(-0.5 * (np.arange(-18, 19) / s) ** 2); ker /= ker.sum()
    pad = np.pad(a, ((18, 18), (0, 0)), mode='edge')
    return [(float(np.convolve(pad[:, 0], ker, 'valid')[i]), float(np.convolve(pad[:, 1], ker, 'valid')[i])) for i in range(nbgn)]


def render_satu(root, g, item, tok, out_mp4, np, Image, ImageDraw, ImageFilter, seed, varian='datar'):
    W, H = g['ukuran']; fps = g['fps']
    src = Image.open(item['path']).convert('RGB')
    sw, sh = src.size
    s = g['lebar_kartu'] / sw
    if sh * s > g['tinggi_kartu_maks']:
        s = g['tinggi_kartu_maks'] / sh
    cw, ch = int(round(sw * s)), int(round(sh * s))
    if s > 1.6:
        peringatan(f'{item["berkas"]}: screenshot kecil, diperbesar {s:.1f}× (bisa kurang tajam)')
    kartu = np.asarray(src.resize((cw, ch), Image.LANCZOS)).astype(np.float32) / 255.0
    kotak = rencana_coret(item, tok, g)
    warna = np.array(rgb(g['stabilo']), np.float32) / 255.0
    garis = []
    for n, k in enumerate(kotak):
        x0, x1 = int(math.floor(k['x0'] * s)), int(math.ceil(k['x1'] * s))
        y0, y1 = int(math.floor(k['y0'] * s)), int(math.ceil(k['y1'] * s))
        x1, y1 = min(cw, x1), min(ch, y1)
        m = topeng_garis(max(2, x1 - x0), max(2, y1 - y0), np, seed * 10 + n)
        garis.append({'x0': x0, 'x1': x1, 'y0': y0, 'y1': y1, 'm': m[:y1 - y0, :x1 - x0]})
    jadwal, t = [], g['mulai_stabilo_dtk']
    for gl in garis:
        dur = max(g['min_baris_dtk'], (gl['x1'] - gl['x0']) / g['kecepatan_px_dtk'])
        jadwal.append((t, dur)); t += dur + g['jeda_baris_dtk']
    t_selesai = t - g['jeda_baris_dtk']
    total = t_selesai + g['tahan_dtk']
    nbgn = int(math.ceil(total * fps))
    luar = np.ones((ch, cw), np.float32)
    semua = np.zeros((ch, cw), np.float32)
    for gl in garis:
        luar[max(0, gl['y0'] - 4):gl['y1'] + 4, max(0, gl['x0'] - 4):gl['x1'] + 4] = 0
        sub = semua[gl['y0']:gl['y1'], gl['x0']:gl['x1']]
        semua[gl['y0']:gl['y1'], gl['x0']:gl['x1']] = np.maximum(sub, gl['m'])
    if garis:
        hx = (min(gl['x0'] for gl in garis) + max(gl['x1'] for gl in garis)) / 2
        hy = (min(gl['y0'] for gl in garis) + max(gl['y1'] for gl in garis)) / 2
    else:
        hx, hy = cw / 2, ch / 2
    jalur = lintasan_ujung(garis, jadwal, cw, hx, hy, nbgn, fps, np)
    xx, yy = np.meshgrid(np.arange(cw, dtype=np.float32), np.arange(ch, dtype=np.float32))
    miring = varian.startswith('miring')
    arah = 1 if varian.endswith('kiri') else -1
    if miring:  # kedalaman: makin jauh dari kalimat (searah sumbu miring), makin lembut
        dof = (np.clip(np.abs(xx - hx) / (0.6 * cw), 0, 1) ** 1.5 * 0.95).astype(np.float32)
    if varian == 'angkat':
        mi = Image.fromarray((semua * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
        m_angkat = np.asarray(mi).astype(np.float32) / 255.0
        m_bay = np.asarray(mi.filter(ImageFilter.GaussianBlur(12))).astype(np.float32) / 255.0
        bx = np.where(m_angkat.any(axis=0))[0]; by = np.where(m_angkat.any(axis=1))[0]
        pcx = (bx[0] + bx[-1]) / 2 if bx.size else cw / 2
        pcy = (by[0] + by[-1]) / 2 if by.size else ch / 2
        kertas = np.median(kartu.reshape(-1, 3), axis=0).astype(np.float32)  # warna kertas (lubang bekas kalimat)
    sudut = Image.new('L', (cw, ch), 0)
    ImageDraw.Draw(sudut).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=g['sudut_kartu'], fill=255)
    pad = 60
    bay = Image.new('L', (cw + 2 * pad, ch + 2 * pad), 0)
    ImageDraw.Draw(bay).rounded_rectangle([pad, pad + 14, pad + cw, pad + ch + 14], radius=g['sudut_kartu'],
                                          fill=210 if varian == 'lampu' else 150)
    bay = bay.filter(ImageFilter.GaussianBlur(22))
    bay_rgba = Image.merge('RGBA', [Image.new('L', bay.size, 0)] * 3 + [bay])
    C0x, C0y = W / 2, g['pusat_y']
    ax = W / 2 + 0.6 * (C0x - cw / 2 + hx - W / 2)
    ay = g['pusat_y'] + 0.6 * (C0y - ch / 2 + hy - g['pusat_y'])
    jenis, lat = sumber_latar(root, g, W, H, fps, total)
    warna_latar = rgb(g['latar'])
    if varian == 'lampu':
        warna_latar = tuple(int(c * 0.45) for c in warna_latar)
    if jenis == 'gambar':
        li = Image.open(lat).convert('RGB')
        r = max(W / li.width, H / li.height)
        li = li.resize((int(math.ceil(li.width * r)), int(math.ceil(li.height * r))), Image.LANCZOS)
        latar_statis = li.crop(((li.width - W) // 2, (li.height - H) // 2, (li.width - W) // 2 + W, (li.height - H) // 2 + H))
    elif jenis is None:
        latar_statis = Image.new('RGB', (W, H), warna_latar)
    tmp = out_mp4.with_suffix('.wav')
    if g['bunyi']:
        bunyi_spidol(jadwal, total, tmp, np)
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-']
    if g['bunyi']:
        cmd += ['-i', str(tmp), '-c:a', 'aac', '-b:a', '192k']
    cmd += ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'medium', '-t', f'{nbgn / fps:.3f}',
            '-movflags', '+faststart', str(out_mp4)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    akhir = None
    f_fokus = 1800.0
    for f in range(nbgn):
        tt = f / fps
        k = kartu.copy()
        for gl, (t0, dur) in zip(garis, jadwal):
            if tt < t0:
                continue
            p = ease_io((tt - t0) / dur)
            w = gl['x1'] - gl['x0']
            ramp = np.clip((p * (w + 8) - np.arange(w, dtype=np.float32)) / 8.0, 0, 1)
            a = gl['m'] * ramp[None, :]
            sub = k[gl['y0']:gl['y1'], gl['x0']:gl['x1']]
            k[gl['y0']:gl['y1'], gl['x0']:gl['x1']] = sub * (1 - a[..., None] * (1 - warna[None, None, :]))
        if f == nbgn - 1:
            akhir = k.copy()
        u_akhir = ease_out((tt - t_selesai) / 0.3) if tt > t_selesai else 0.0
        if varian == 'angkat':
            k_dasar = k
            k = k * (1 - 0.30 * u_akhir)
            # kalimat diangkat dari kertas: bekasnya jadi kertas kosong agak gelap (tanpa teks hantu di bawahnya)
            lub = np.clip(m_angkat * u_akhir * 3.0, 0, 1)[..., None]
            k = k * (1 - lub) + (kertas * (1 - 0.30 * u_akhir) * 0.92)[None, None, :] * lub
        elif g['redup'] > 0 and varian != 'lampu':
            k = k + (1 - k) * (g['redup'] * u_akhir * luar)[..., None]
        if varian == 'lampu':
            lx, ly = jalur[f]
            L = np.exp(-0.5 * (((xx - lx) / (0.34 * cw)) ** 2 + ((yy - ly) / (0.22 * cw)) ** 2))
            masuk = ease_out(tt / 0.5)
            terang = 0.10 + 1.0 * (L ** 0.8) * masuk
            k = k * terang[..., None] * (1 - (1 - np.array([1.0, 0.95, 0.84], np.float32)) * (L * 0.7)[..., None])
        if miring:
            kb = np.asarray(Image.fromarray((np.clip(k, 0, 1) * 255).astype(np.uint8)).filter(
                ImageFilter.GaussianBlur(3.4))).astype(np.float32) / 255.0
            k = k * (1 - dof[..., None]) + kb * dof[..., None]
        kimg = Image.fromarray((np.clip(k, 0, 1) * 255 + 0.5).astype(np.uint8))
        if varian == 'angkat' and u_akhir > 0:
            sc, dy = 1 + 0.07 * u_akhir, -8 * u_akhir
            aff = (1 / sc, 0, pcx - pcx / sc, 0, 1 / sc, pcy - (pcy + dy) / sc)
            dasar = Image.fromarray((np.clip(k_dasar, 0, 1) * 255 + 0.5).astype(np.uint8))
            bayang = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
            bayang.putalpha(Image.fromarray((m_bay * 150 * u_akhir).astype(np.uint8)))
            bayang = bayang.transform((cw, ch), Image.AFFINE, (1 / sc, 0, pcx - pcx / sc, 0, 1 / sc, pcy - (pcy + 12 * u_akhir) / sc),
                                      resample=Image.BILINEAR)
            keping = dasar.convert('RGBA')
            keping.putalpha(Image.fromarray((m_angkat * 255).astype(np.uint8)))
            keping = keping.transform((cw, ch), Image.AFFINE, aff, resample=Image.BICUBIC)
            kimg = kimg.convert('RGBA'); kimg.alpha_composite(bayang); kimg.alpha_composite(keping)
            kimg = kimg.convert('RGB')
        kimg.putalpha(sudut)
        e = 0.94 + 0.06 * ease_out(tt / g['masuk_dtk'])
        op = ease_out(tt / g['masuk_dtk'])
        z = 1 + (g['dorong_akhir'] - 1) * ease_io(tt / total)
        S = e * z * (1.02 if miring else 1.0)
        cx = ax + (C0x - ax) * S
        cy = ay + (C0y - ay) * S
        th = 0.0
        if miring:
            th = math.radians(arah * (30 - 12 * ease_io(tt / total)))
            jx = cx + (jalur[f][0] - cw / 2) * S * math.cos(th)
            cx -= 0.30 * (jx - W / 2)

        def proyeksi(lx, ly):
            X, Z, Y = lx * S * math.cos(th), lx * S * math.sin(th), ly * S
            return cx + f_fokus * X / (f_fokus + Z), cy + f_fokus * Y / (f_fokus + Z)

        if jenis == 'video':
            buf = lat.stdout.read(W * H * 3)
            fr_lat = Image.frombuffer('RGB', (W, H), buf, 'raw', 'RGB', 0, 1) if len(buf) == W * H * 3 else Image.new('RGB', (W, H), warna_latar)
            kanvas = fr_lat.convert('RGBA')
        else:
            kanvas = latar_statis.convert('RGBA')
        if g['bayangan']:
            sud = [(-cw / 2 - pad, -ch / 2 - pad), (cw / 2 + pad, -ch / 2 - pad), (cw / 2 + pad, ch / 2 + pad), (-cw / 2 - pad, ch / 2 + pad)]
            src_b = [(0, 0), (cw + 2 * pad, 0), (cw + 2 * pad, ch + 2 * pad), (0, ch + 2 * pad)]
            b = bay_rgba.transform((W, H), Image.PERSPECTIVE, koef_perspektif([proyeksi(*p) for p in sud], src_b, np),
                                   resample=Image.BILINEAR)
            if op < 1:
                b.putalpha(b.getchannel('A').point(lambda v: int(v * op)))
            kanvas.alpha_composite(b)
        sud = [(-cw / 2, -ch / 2), (cw / 2, -ch / 2), (cw / 2, ch / 2), (-cw / 2, ch / 2)]
        ki = kimg.transform((W, H), Image.PERSPECTIVE, koef_perspektif([proyeksi(*p) for p in sud], [(0, 0), (cw, 0), (cw, ch), (0, ch)], np),
                            resample=Image.BICUBIC)
        if op < 1:
            ki.putalpha(ki.getchannel('A').point(lambda v: int(v * op)))
        kanvas.alpha_composite(ki)
        enc.stdin.write(kanvas.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()
    if jenis == 'video':
        lat.kill()
    if tmp.exists():
        tmp.unlink()
    if enc.returncode != 0:
        gagal(f'ffmpeg gagal merender {out_mp4.name}')
    return {'kotak': kotak, 'garis': garis, 'skala': s, 'kartu_akhir': akhir, 'jadwal': jadwal, 'durasi': round(nbgn / fps, 3)}


def periksa(item, tok, r, log_dir, np, Image, ImageDraw):
    """Ukur ulang dari kartu akhir: cakupan tinta, tumpang ke baris tetangga, OCR ulang."""
    s = r['skala']
    k = r['kartu_akhir']
    H_, W_ = k.shape[:2]
    kuning = (k[..., 2] < k[..., 0] - 0.12)  # biru turun = tersapu stabilo
    B = item['baris']
    cak, tumpang = [], 0
    for kt, gl in zip(r['kotak'], r['garis']):
        y0, y1 = int(kt['iy0'] * s), int(math.ceil(kt['iy1'] * s))
        x0, x1 = int(kt['ix0'] * s), int(math.ceil(kt['ix1'] * s))
        band = kuning[y0:y1, x0:x1]
        kol = band.any(axis=0) if band.size else np.array([False])
        cak.append(float(kol.mean()))
        i = kt['baris']
        for nb in (i - 1, i + 1):
            if 0 <= nb < len(B):
                ny0, ny1 = B[nb]['iy0'] * s, B[nb]['iy1'] * s
                tumpang = max(tumpang, max(0.0, min(gl['y1'], ny1) - max(gl['y0'], ny0)))
    img = Image.fromarray((np.clip(k, 0, 1) * 255 + 0.5).astype(np.uint8))
    p_akhir = log_dir / f'akhir-{Path(item["berkas"]).stem}.png'
    img.save(p_akhir)
    cek = img.copy()
    d = ImageDraw.Draw(cek)
    for kt in r['kotak']:
        l = B[kt['baris']]
        d.rectangle([l['x0'] * s, l['iy0'] * s, l['x1'] * s, l['iy1'] * s], outline=(0, 170, 80), width=2)
        d.rectangle([kt['x0'] * s, kt['y0'] * s, kt['x1'] * s, kt['y1'] * s], outline=(220, 30, 30), width=2)
    cek.save(log_dir / f'cek-{Path(item["berkas"]).stem}.png')
    target = norm(' '.join(B[i]['kata'][j]['t'] for i, j in tok))
    return {'cakupan_min': round(min(cak) if cak else 0, 3), 'tumpang_px': round(tumpang, 1), 'p_akhir': p_akhir,
            'target_norm': target}


def lembar(items_rend, path, Image, ImageDraw):
    kol, lebar = 2, 700
    sel = []
    for it, kotak in items_rend:
        im = Image.open(it['path']).convert('RGB')
        s = lebar / im.width
        im = im.resize((lebar, int(im.height * s)), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        for kt in kotak:
            d.rectangle([kt['x0'] * s, kt['y0'] * s, kt['x1'] * s, kt['y1'] * s], outline=(230, 180, 0), width=3)
        d.rectangle([0, 0, lebar - 1, 30], fill=(20, 20, 20))
        d.text((8, 8), it['berkas'] + ('  DITOLAK: ' + it['tolak'] if it.get('tolak') else ''), fill=(255, 255, 255))
        sel.append(im)
    if not sel:
        return
    baris = [sel[i:i + kol] for i in range(0, len(sel), kol)]
    tinggi = [max(x.height for x in b) for b in baris]
    L = Image.new('RGB', (kol * lebar + (kol + 1) * 16, sum(tinggi) + (len(baris) + 1) * 16), (40, 40, 40))
    y = 16
    for b, h in zip(baris, tinggi):
        x = 16
        for im in b:
            L.paste(im, (x, y)); x += lebar + 16
        y += h + 16
    L.save(path)


def grid_varian(paths, out, g):
    """Satu layar berisi semua varian (kotak 360x640), untuk membandingkan."""
    W, H = g['ukuran']
    n = len(paths)
    kol = 3
    bar = (n + kol - 1) // kol
    w, h = W // kol, H // kol
    y0 = (H - bar * h) // 2
    inp, fl, tata = [], [], []
    for i, p in enumerate(paths):
        inp += ['-i', str(p)]
        fl.append(f'[{i}:v]scale={w}:{h},setsar=1[v{i}]')
        r, c = divmod(i, kol)
        sisa = n - r * kol
        off = (W - min(kol, sisa) * w) // 2
        tata.append(f'{off + c * w}_{y0 + r * h}')
    isi = ''.join(f'[v{i}]' for i in range(n))
    fl.append(f'color=c={g["latar"]}:s={W}x{H}:r={g["fps"]}[bg]')
    fl.append(f'{isi}xstack=inputs={n}:layout={"|".join(tata)}:fill={g["latar"]}[st]')
    fl.append(f'[bg][st]overlay=0:{y0 if False else 0}:shortest=1[o]')
    # xstack keluarannya selebar isi; taruh di tengah kanvas
    fl[-1] = f'[bg][st]overlay=(W-w)/2:(H-h)/2:shortest=1[o]'
    tata_rel = []
    for i in range(n):
        r, c = divmod(i, kol)
        sisa = n - r * kol
        off = (kol * w - min(kol, sisa) * w) // 2
        tata_rel.append(f'{off + c * w}_{r * h}')
    fl[-2] = f'{isi}xstack=inputs={n}:layout={"|".join(tata_rel)}:fill={g["latar"]}[st]'
    cmd = ['ffmpeg', '-v', 'error', '-y'] + inp + ['-filter_complex', ';'.join(fl), '-map', '[o]', '-map', '0:a?',
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        peringatan('gagal membuat layar varian: ' + r.stderr.strip()[:200])
    else:
        log(f'[OK] {out.name} (semua varian dalam satu layar)')


def perintah_buat(a):
    np, Image, ImageDraw, ImageFilter = impor()
    root = akar(); g = baca_gaya(root)
    t0 = time.time()
    paths = daftar_gambar(root, g)
    out = root / 'hasil'; log_dir = out / 'log'
    log_dir.mkdir(parents=True, exist_ok=True)
    pil = {}
    pp = out / 'pilihan.json'
    if pp.exists():
        pil.update(json.loads(pp.read_text()))
    for x in a.pilih or []:
        b, v = x.split('=', 1)
        pil[b] = [int(n) for n in v.split(',')] if re.fullmatch(r'[\d,]+', v) else v
    if not pil:
        gagal('belum ada pilihan kalimat. Jalankan "baca", lalu tulis hasil/pilihan.json atau pakai --pilih berkas=nomor')
    daftar_var = VARIAN if (a.varian or g['varian']) == 'semua' else [a.varian or g['varian']]
    for v in daftar_var:
        if v not in VARIAN:
            gagal(f'varian "{v}" tidak ada. Pilihan: {", ".join(VARIAN)}, atau semua')
    data = analisis(root, g, np, Image, paths)
    peta = {it['berkas']: it for it in data}
    lap, jadi, lembar_isi, akhir_ocr = [], [], [], []
    for n, (berkas, v) in enumerate(pil.items()):
        it = peta.get(berkas) or peta.get(Path(berkas).name)
        if it is None:
            peringatan(f'{berkas}: tidak ada di folder screenshot, dilewati'); continue
        if it['tolak']:
            log(f'[DITOLAK] {berkas}: {it["tolak"]}')
            lap.append({'berkas': berkas, 'ditolak': it['tolak']}); lembar_isi.append((it, [])); continue
        tok, err = pilih_token(it, v)
        if err:
            log(f'[DITOLAK] {berkas}: {err}')
            lap.append({'berkas': berkas, 'ditolak': err}); lembar_isi.append((it, [])); continue
        nb = len({i for i, _ in tok})
        if nb > g['maks_baris']:
            peringatan(f'{berkas}: kalimat {nb} baris (saran maks {g["maks_baris"]}); tetap dirender')
        tr = time.time()
        r, berkas_var = None, []
        for var in daftar_var:
            nama = f'stabilo-{Path(berkas).stem}' + ('' if var == 'datar' else f'-{var}') + '.mp4'
            rv = render_satu(root, g, it, tok, out / nama, np, Image, ImageDraw, ImageFilter, seed=n + 1, varian=var)
            berkas_var.append(out / nama)
            if r is None:
                r = rv
        mp4 = berkas_var[0]
        if len(berkas_var) > 1:
            grid_varian(berkas_var, out / f'varian-{Path(berkas).stem}.mp4', g)
        c = periksa(it, tok, r, log_dir, np, Image, ImageDraw)
        lembar_isi.append((it, r['kotak']))
        akhir_ocr.append((berkas, c))
        lap.append({'berkas': berkas, 'hasil': str(mp4.relative_to(root)), 'varian': {v: str(p.relative_to(root)) for v, p in zip(daftar_var, berkas_var)}, 'kalimat': ' '.join(
            it['baris'][i]['kata'][j]['t'] for i, j in tok), 'baris': nb, 'durasi_dtk': r['durasi'],
            'cakupan_min': c['cakupan_min'], 'tumpang_px': c['tumpang_px'],
            'jadwal_sapuan': [[round(x, 3), round(y, 3)] for x, y in r['jadwal']],
            'tinggi_huruf_px': it.get('tinggi_huruf_px'), 'buram': it.get('buram'), 'render_dtk': round(time.time() - tr, 1)})
        jadi.append(mp4)
        log(f'[OK] {mp4.name}: {nb} baris, {r["durasi"]} dtk, cakupan {c["cakupan_min"]:.0%}, tumpang {c["tumpang_px"]} px')
    # OCR ulang semua kartu akhir sekaligus
    if akhir_ocr:
        ulang = ocr([c['p_akhir'] for _, c in akhir_ocr])
        for (berkas, c), e in zip(akhir_ocr, ulang):
            teks = norm(' '.join(b['teks'] for b in (e.get('baris') or [])))
            tgt = c['target_norm']
            m = difflib.SequenceMatcher(None, teks, tgt, autojunk=False)
            blok = sum(x.size for x in m.get_matching_blocks())
            rasio = blok / max(1, len(tgt))
            for L in lap:
                if L.get('berkas') == berkas:
                    L['ocr_ulang'] = round(rasio, 3)
            if rasio < 0.9:
                peringatan(f'{berkas}: kalimat tidak terbaca utuh di hasil (OCR ulang {rasio:.0%})')
    for L in lap:
        if 'cakupan_min' in L and L['cakupan_min'] < 0.95:
            peringatan(f'{L["berkas"]}: cakupan stabilo {L["cakupan_min"]:.0%} (batas 95%)')
        if L.get('tumpang_px', 0) > 0:
            peringatan(f'{L["berkas"]}: stabilo menumpang baris tetangga {L["tumpang_px"]} px')
    lembar(lembar_isi, log_dir / 'lembar-deteksi.png', Image, ImageDraw)
    if g['gabung'] and len(jadi) > 1:
        daftar = log_dir / 'gabung.txt'
        daftar.write_text(''.join(f"file '{p.resolve()}'\n" for p in jadi))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(daftar), '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-crf', '17', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
                        str(out / 'stabilo-semua.mp4')], check=False)
        log('[OK] stabilo-semua.mp4 (semua klip berurutan)')
    rep = {'versi': 'jurus-03 v1', 'mulai': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t0)),
           'waktu_kerja_dtk': round(time.time() - t0, 1), 'gaya': {k: g[k] for k in BAWAAN}, 'klip': lap}
    (log_dir / 'laporan.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    ok = sum(1 for L in lap if 'hasil' in L)
    log(f'\nSelesai: {ok} klip jadi, {len(lap) - ok} ditolak, {rep["waktu_kerja_dtk"]} dtk. Laporan: hasil/log/laporan.json')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    sp.add_parser('cek')
    sp.add_parser('baca')
    b = sp.add_parser('buat')
    b.add_argument('--pilih', action='append', help='berkas.png=nomor[,nomor] atau berkas.png=teks kalimat')
    b.add_argument('--varian', help='datar | miring-kiri | miring-kanan | lampu | angkat | semua')
    a = ap.parse_args()
    {'cek': perintah_cek, 'baca': perintah_baca, 'buat': perintah_buat}[a.cmd](a)


if __name__ == '__main__':
    main()
