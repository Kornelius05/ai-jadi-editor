#!/usr/bin/env python3
"""Match cut satu kata di banyak screenshot judul.

Judul gonta-ganti cepat, satu kata (mis. "Viral") diam terkunci di tengah dan distabilo.
Panduan lengkap: SKILL.md di folder skill ini.

Perintah:
  python3 matchcut.py cek                      # cek prasyarat
  python3 matchcut.py kata-bersama             # cari kata yang ada di (hampir) semua screenshot
  python3 matchcut.py buat --kata Viral        # deteksi + render + periksa, hasil di hasil/
"""
import argparse, json, math, re, shutil, subprocess, sys, time, wave
from pathlib import Path

SKRIP = Path(__file__).resolve().parent
EKS = {'.png', '.jpg', '.jpeg', '.webp'}

BAWAAN = {
    "kata": None,
    "folder_screenshot": "screenshot",
    "ukuran": [1080, 1920],
    "fps": 30,
    "latar": "#0F1012",
    "bingkai": "#FFFFFF",
    "stabilo": "#FFE14D",
    "aksen": "#FFE14D",
    "pusat_kata": [540, 900],
    "jendela": [1000, 720],
    "tinggi_kata_px": 110,
    "pendaratan_dtk": 3.0,
    "tahan_dtk": 0.6,
    "bingkai_awal": 6,
    "bingkai_akhir": 2,
    "dorong_akhir": 1.06,
    "garis_progres": True,
    "bunyi": True,
    "samakan_terang": True,
    "tinggi_min_sumber_px": 30,
    "tepi_maks_px": 3.0,
}


def log(*a):
    print(*a, flush=True)


def peringatan(msg):
    print('[PERINGATAN] ' + msg, flush=True)


def gagal(msg):
    print('[GAGAL] ' + msg, flush=True)
    sys.exit(1)


def warna(h, alfa=None):
    h = h.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    a = int(h[6:8], 16) if len(h) == 8 else 255
    return (r, g, b, a if alfa is None else alfa)


def muat_gaya(akar):
    g = dict(BAWAAN)
    p = akar / 'gaya.json'
    if p.exists():
        try:
            isi = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            gagal(f'gaya.json tidak bisa dibaca ({e}). Perbaiki format JSON-nya.')
        for k, v in isi.items():
            if not k.startswith('_'):
                g[k] = v
    return g


def urut_alami(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', p.name)]


def daftar_gambar(folder):
    if not folder.is_dir():
        gagal(f'folder {folder} tidak ada. Taruh screenshot judul di folder itu.')
    fs = sorted([f for f in folder.iterdir() if f.suffix.lower() in EKS and not f.name.startswith('.')], key=urut_alami)
    if not fs:
        gagal(f'tidak ada gambar (.png/.jpg/.webp) di {folder}.')
    return fs


# ---------- prasyarat ----------
def cmd_cek(a, akar):
    ok = True
    log('python', sys.version.split()[0])
    if sys.version_info < (3, 9):
        ok = False; log('  perlu Python 3.9 ke atas')
    for m in ('numpy', 'PIL'):
        try:
            __import__(m); log(f'{m} ada')
        except ImportError:
            ok = False; log(f'{m} BELUM ADA (pip install {"pillow" if m == "PIL" else m})')
    if shutil.which('ffmpeg'):
        log('ffmpeg ada')
    else:
        ok = False; log('ffmpeg BELUM ADA')
    if sys.platform == 'darwin' and shutil.which('osascript'):
        log('OCR bawaan macOS (Vision) tersedia')
    else:
        ok = False; log('OCR bawaan macOS tidak tersedia: skill ini saat ini hanya jalan di Mac')
    log('SIAP' if ok else 'BELUM SIAP')
    return 0 if ok else 1


# ---------- OCR ----------
SERUPA = {'l': '[lI1|]', 'I': '[Il1|]', 'i': '[iíl1]', '1': '[1lI]', 'O': '[O0]', 'o': '[o0]', '0': '[0Oo]'}


def pola_kata(kata):
    return ''.join(SERUPA.get(c, re.escape(c)) for c in kata)


def ocr(paths, kata=None):
    pola = pola_kata(kata) if kata else 'qzqzqzqz'
    cmd = ['osascript', '-l', 'JavaScript', str(SKRIP / 'ocr_mac.js'), pola] + [str(p) for p in paths]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        gagal('OCR gagal: ' + r.stderr.strip()[:400])
    return json.loads(r.stdout)


def kotak_px(k, W, H):
    """Kotak Vision (0..1, asal kiri bawah) -> piksel [x, y, w, h] asal kiri atas."""
    x, y, w, h = k
    return [x * W, (1 - y - h) * H, w * W, h * H]


# ---------- ukur tinta kata ----------
def komponen(mask):
    """Label komponen terhubung (8 tetangga) hanya dengan numpy. Kembali: daftar (x0, y0, x1, y1, jumlah piksel)."""
    import numpy as np
    H, W = mask.shape
    BESAR = np.int64(H * W + 10)
    lab = np.where(mask, np.arange(1, H * W + 1, dtype=np.int64).reshape(H, W), BESAR)
    while True:
        p = np.pad(lab, 1, constant_values=BESAR)
        m = lab.copy()
        for dy in (0, 1, 2):
            for dx in (0, 1, 2):
                if dy == 1 and dx == 1:
                    continue
                m = np.minimum(m, p[dy:dy + H, dx:dx + W])
        m = np.where(mask, m, BESAR)
        if np.array_equal(m, lab):
            break
        lab = m
    hasil = []
    for v in np.unique(lab[mask]):
        ys, xs = np.where(lab == v)
        hasil.append((int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()), int(len(xs))))
    return hasil


def ukur_tinta(arr, kk, wilayah=None):
    """Kotak tinta ketat sebuah kata.
    arr: gambar HxWx3. kk: kotak kata dari OCR [x, y, w, h] (piksel). wilayah: [x0, y0, x1, y1] area cari (opsional).
    Cara: latar = median tepi area, tinta = piksel yang beda jelas dari latar, lalu komponen terhubung 2D.
    Komponen dipilih bila berada di kolom kata DAN menembus badan baris kata (bukan ekor huruf baris atas/bawah)."""
    import numpy as np
    H, W, _ = arr.shape
    x0, y0, w, h = kk
    if wilayah is None:
        wilayah = [x0 - 0.5 * h, y0 - 0.12 * h, x0 + w + 0.5 * h, y0 + h + 0.12 * h]
    a0, b0 = max(0, int(wilayah[0])), max(0, int(wilayah[1]))
    a1, b1 = min(W, int(math.ceil(wilayah[2]))), min(H, int(math.ceil(wilayah[3])))
    reg = arr[b0:b1, a0:a1].astype(np.float32)
    if reg.shape[0] < 4 or reg.shape[1] < 4:
        return None
    tepi = np.concatenate([reg[0], reg[-1], reg[:, 0], reg[:, -1]])
    latar = np.median(tepi, axis=0)
    jarak = np.sqrt(((reg - latar) ** 2).sum(-1))
    dmaks = np.percentile(jarak, 99.5)
    if dmaks < 40:
        return None
    m = jarak > 0.45 * dmaks
    kx0, kx1 = x0 - a0, x0 + w - a0
    ky0, ky1 = y0 - b0, y0 + h - b0
    marg = 0.06 * h
    kom = [c for c in komponen(m) if c[4] >= 3]
    pilih = [c for c in kom
             if kx0 - marg <= (c[0] + c[2]) / 2 <= kx1 + marg      # di kolom kata
             and c[3] > ky0 + 0.35 * h and c[1] < ky1 - 0.35 * h]  # menembus badan baris kata
    if not pilih:
        return None
    pilih.sort(key=lambda c: c[0])
    mt = max(c[3] - c[1] + 1 for c in pilih)
    # buang tanda baca di ujung (koma, titik, kutip): komponen pendek paling kiri/kanan
    while len(pilih) > 1 and (pilih[-1][3] - pilih[-1][1] + 1) < 0.45 * mt and pilih[-1][2] > max(c[2] for c in pilih[:-1]):
        pilih.pop()
    while len(pilih) > 1 and (pilih[0][3] - pilih[0][1] + 1) < 0.45 * mt and pilih[0][0] < min(c[0] for c in pilih[1:]):
        pilih.pop(0)
    c0 = min(c[0] for c in pilih); c1 = max(c[2] for c in pilih)
    t0 = min(c[1] for c in pilih); t1 = max(c[3] for c in pilih)
    # tepi subpiksel: titik di mana liputan tinta melewati 50% (sama di sumber dan di video jadi)
    lun = np.clip((jarak - 0.15 * dmaks) / (0.7 * dmaks), 0, 1)

    def tepi_sub(prof, dari_awal):
        idx = range(len(prof)) if dari_awal else range(len(prof) - 1, -1, -1)
        sebelum = None
        for i in idx:
            if prof[i] >= 0.5:
                if sebelum is None:
                    return float(i)
                v0, v1 = prof[sebelum], prof[i]
                return float(sebelum + (i - sebelum) * (0.5 - v0) / max(v1 - v0, 1e-6))
            sebelum = i
        return None
    r0, r1 = max(0, t0 - 2), min(lun.shape[0], t1 + 3)
    q0, q1 = max(0, c0 - 2), min(lun.shape[1], c1 + 3)
    pk = lun[t0:t1 + 1, q0:q1].max(0)
    pb = lun[r0:r1, c0:c1 + 1].max(1)
    kiri_s, kanan_s = tepi_sub(pk, True), tepi_sub(pk, False)
    atas_s, bawah_s = tepi_sub(pb, True), tepi_sub(pb, False)
    if None in (kiri_s, kanan_s, atas_s, bawah_s):
        kiri_s, kanan_s, atas_s, bawah_s = c0 - q0 - 0.5, c1 - q0 + 0.5, t0 - r0 - 0.5, t1 - r0 + 0.5
    kiri_s += a0 + q0; kanan_s += a0 + q0; atas_s += b0 + r0; bawah_s += b0 + r0
    # ketajaman: lebar tepi = kontras / gradien tajam (px). Teks tajam ±1-2 px, buram >3 px.
    sub = jarak[t0:t1 + 1, c0:c1 + 1]
    gx = np.abs(np.diff(sub, axis=1)); gy = np.abs(np.diff(sub, axis=0))
    g99 = max(np.percentile(gx, 99), np.percentile(gy, 99), 1e-6)
    lebar_tepi = float(dmaks / g99)
    return {
        'kiri': int(a0 + c0), 'kanan': int(a0 + c1), 'atas': int(b0 + t0), 'bawah': int(b0 + t1),
        'lebar': round(kanan_s - kiri_s, 2), 'tinggi': round(bawah_s - atas_s, 2),
        'pusat': [round((kiri_s + kanan_s) / 2, 2), round((atas_s + bawah_s) / 2, 2)],
        'latar': [float(v) for v in latar], 'lebar_tepi_px': round(lebar_tepi, 2),
    }


def posisi_baris(kk, kb):
    x0, _, w, _ = kk
    lx, _, lw, _ = kb
    kiri = (x0 - lx) / max(lw, 1)
    kanan = (lx + lw - x0 - w) / max(lw, 1)
    if kiri < 0.03:
        return 'awal baris'
    if kanan < 0.03:
        return 'akhir baris'
    return 'tengah baris'


def deteksi(fs, kata, gaya, folder_log):
    import numpy as np
    from PIL import Image
    hasil_ocr = ocr(fs, kata)
    kartu = []
    for f, ro in zip(fs, hasil_ocr):
        im = Image.open(f).convert('RGB')
        arr = np.asarray(im)
        W, H = im.size
        isi = {'berkas': f.name, 'ukuran': [W, H], 'status': 'dipakai', 'alasan': ''}
        temu = []
        for b in (ro.get('baris') or []):
            for t in b['temu']:
                temu.append((kotak_px(t['kotak'], W, H), kotak_px(b['kotak'], W, H), t['teks'], b['teks']))
        if not temu:
            isi.update(status='ditolak', alasan=f'kata "{kata}" tidak terbaca di gambar ini')
            kartu.append(isi); continue
        if len(temu) > 1:
            peringatan(f'{f.name}: kata muncul {len(temu)} kali, dipakai yang paling besar')
            temu.sort(key=lambda t: -t[1][3])
        kk, kb, teks_kata, teks_baris = temu[0]
        u = ukur_tinta(arr, kk)
        if u is None:
            isi.update(status='ditolak', alasan='kontras kata terlalu rendah untuk diukur')
            kartu.append(isi); continue
        isi.update(ocr_kata=[round(v, 1) for v in kk], ocr_baris=[round(v, 1) for v in kb], terbaca=teks_kata,
                   baris=teks_baris, posisi=posisi_baris(kk, kb), **u)
        if u['tinggi'] < gaya['tinggi_min_sumber_px']:
            isi.update(status='ditolak', alasan=f'resolusi terlalu rendah: tinggi kata {u["tinggi"]} px '
                                                f'(minimal {gaya["tinggi_min_sumber_px"]} px). Ambil ulang screenshot yang lebih besar/tajam.')
        elif u['lebar_tepi_px'] > gaya['tepi_maks_px']:
            isi.update(status='ditolak', alasan=f'gambar buram: tepi huruf {u["lebar_tepi_px"]} px '
                                                f'(maksimal {gaya["tepi_maks_px"]} px).')
        elif abs(u['lebar'] - kk[2]) > 0.35 * kk[2]:
            peringatan(f'{f.name}: lebar tinta ({u["lebar"]} px) beda jauh dari kotak OCR ({kk[2]:.0f} px), cek lembar deteksi')
        kartu.append(isi)
    lembar_deteksi(fs, kartu, folder_log)
    return kartu


def lembar_deteksi(fs, kartu, folder_log):
    from PIL import Image, ImageDraw
    (folder_log / 'deteksi').mkdir(parents=True, exist_ok=True)
    W = 900
    blok = []
    for f, k in zip(fs, kartu):
        im = Image.open(f).convert('RGB')
        d = ImageDraw.Draw(im)
        if 'kiri' in k:
            tb = max(3, int(k['tinggi'] * 0.06))
            d.rectangle([k['kiri'] - tb * 2, k['atas'] - tb * 2, k['kanan'] + tb * 2, k['bawah'] + tb * 2],
                        outline=(255, 200, 0), width=tb)
        im.save(folder_log / 'deteksi' / (Path(k['berkas']).stem + '.png'))
        s = min(1.0, W / im.width)
        im = im.resize((int(im.width * s), int(im.height * s)))
        lab = Image.new('RGB', (W, 30), (30, 30, 30))
        teks = f"{k['berkas']}  |  {k['status']}" + (f"  |  {k.get('posisi', '')}  |  tinggi {k.get('tinggi', '-')} px" if 'tinggi' in k else '')
        if k['alasan']:
            teks += '  |  ' + k['alasan'][:80]
        ImageDraw.Draw(lab).text((8, 8), teks, fill=(255, 220, 0) if k['status'] == 'dipakai' else (255, 90, 90))
        blok += [lab, im]
    tinggi = sum(b.height for b in blok)
    sheet = Image.new('RGB', (W, tinggi), (70, 70, 70))
    y = 0
    for b in blok:
        sheet.paste(b, (0, y)); y += b.height
    sheet.save(folder_log / 'lembar-deteksi.png')


# ---------- jadwal potong ----------
def jadwal(n_kartu, gaya):
    fps = gaya['fps']
    L = max(1, round(gaya['pendaratan_dtk'] * fps))
    a, b = float(gaya['bingkai_awal']), float(gaya['bingkai_akhir'])
    rata = (a + b) / 2
    perkiraan = L / rata
    if n_kartu == 1:
        n = 0
    else:
        calon = [k for k in range(n_kartu - 1, int(perkiraan * 2) + n_kartu + 2, n_kartu)]
        n = min(calon, key=lambda k: abs(k - perkiraan))
        while n > n_kartu - 1 and n * 2 > L:
            n -= n_kartu
    if n == 0:
        return [], L
    mentah = [a + (b - a) * i / max(1, n - 1) for i in range(n)]
    f = L / sum(mentah)
    mentah = [max(2.0, x * f) for x in mentah]
    f = L / sum(mentah)
    mentah = [x * f for x in mentah]
    durs, sisa = [], 0.0
    for x in mentah:
        v = x + sisa
        r = max(2, int(round(v)))
        sisa = v - r
        durs.append(r)
    durs[-1] += L - sum(durs)
    if durs[-1] < 2:
        peringatan('pendaratan terlalu cepat untuk jumlah kartu ini; ritme diperlambat')
    potong, t = [], 0
    for i, d in enumerate(durs):
        potong.append({'kartu': i % n_kartu, 'mulai': t, 'bingkai': d})
        t += d
    return potong, L


# ---------- render ----------
def _ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def render(fs, kartu, gaya, akar, nama, folder_log):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    pakai = [(f, k) for f, k in zip(fs, kartu) if k['status'] == 'dipakai']
    N = len(pakai)
    CW, CH = gaya['ukuran']
    fps = gaya['fps']
    cx, cy = gaya['pusat_kata']
    JW, JH = gaya['jendela']
    Ht = float(gaya['tinggi_kata_px'])
    jx0, jy0 = int(cx - JW / 2), int(cy - JH / 2)
    potong, L = jadwal(N, gaya)
    T_tahan = max(1, round(gaya['tahan_dtk'] * fps))
    total = L + T_tahan
    dorong = float(gaya['dorong_akhir'])

    sumber = []
    for f, k in pakai:
        im = Image.open(f).convert('RGB')
        sumber.append(im)
    # samakan terang latar antarkartu (penguatan seragam per kartu, maks ±10%)
    lat = [np.mean(k['latar']) for _, k in pakai]
    acuan = float(np.median(lat))
    for (_, k), l in zip(pakai, lat):
        g = acuan / max(l, 1) if gaya['samakan_terang'] else 1.0
        k['penguat'] = float(min(1.1, max(0.9, g)))
        k['skala'] = Ht / k['tinggi']

    latar = warna(gaya['latar'])[:3]
    stab = np.array(warna(gaya['stabilo'])[:3], np.float32) / 255
    aksen = warna(gaya['aksen'])
    bingkai = warna(gaya['bingkai'], 56)

    # topeng sudut bulat jendela
    topeng = Image.new('L', (JW, JH), 0)
    ImageDraw.Draw(topeng).rounded_rectangle([0, 0, JW - 1, JH - 1], radius=24, fill=255)

    dasar = Image.new('RGB', (CW, CH), latar)
    ovl_bingkai = Image.new('RGBA', (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(ovl_bingkai).rounded_rectangle([jx0 - 2, jy0 - 2, jx0 + JW + 1, jy0 + JH + 1], radius=26, outline=bingkai, width=2)

    def kartu_jendela(i, S, stabilo=True):
        im, (_, k) = sumber[i], pakai[i]
        wx, wy = k['pusat']
        # titik kanvas (X, Y) -> sumber (wx + (X - cx)/S, wy + (Y - cy)/S)
        ox = wx + (jx0 - cx) / S
        oy = wy + (jy0 - cy) / S
        lat_k = tuple(int(v) for v in k['latar'])
        res = Image.BICUBIC
        out = im.transform((JW, JH), Image.AFFINE, (1 / S, 0, ox, 0, 1 / S, oy), resample=res, fillcolor=lat_k)
        a = np.asarray(out).astype(np.float32)
        if abs(k['penguat'] - 1) > 0.005:
            a = np.clip(a * k['penguat'], 0, 255)
        # stabilo (multiply) di belakang kata
        hw = k['lebar'] * S / 2; hh = k['tinggi'] * S / 2
        px, pt, pb = 0.16 * Ht, 0.16 * Ht, 0.20 * Ht
        sx0, sx1 = int(cx - hw - px) - jx0, int(cx + hw + px) - jx0
        sy0, sy1 = int(cy - hh - pt) - jy0, int(cy + hh + pb) - jy0
        sx0, sy0 = max(0, sx0), max(0, sy0)
        sx1, sy1 = min(JW, sx1), min(JH, sy1)
        if stabilo:
            a[sy0:sy1, sx0:sx1] *= stab
        return a, (sx0 + jx0, sy0 + jy0, sx1 + jx0, sy1 + jy0)

    # kalibrasi di ruang hasil: render tiap kartu, ukur kata yang benar-benar tampil, koreksi posisi + skala (2 putaran).
    # Perlu karena pembesaran menghaluskan tepi huruf, jadi ukuran di sumber tidak persis sama dengan yang dilihat penonton.
    wcx, wcy = cx - jx0, cy - jy0
    for _ in range(2):
        for i in range(N):
            k = pakai[i][1]
            S = k['skala']
            a, _ = kartu_jendela(i, S, stabilo=False)
            Ws, Hs = k['lebar'] * S, Ht
            kk_w = [wcx - Ws / 2, wcy - Hs / 2, Ws, Hs]
            u = ukur_tinta(a.astype(np.uint8), kk_w, [kk_w[0] - 0.3 * Ht, kk_w[1] - 0.25 * Ht, kk_w[0] + Ws + 0.3 * Ht, kk_w[1] + Hs + 0.25 * Ht])
            if u is None:
                continue
            k['pusat'] = [k['pusat'][0] + (u['pusat'][0] - wcx) / S, k['pusat'][1] + (u['pusat'][1] - wcy) / S]
            k['skala'] = S * Ht / max(u['tinggi'], 1)
            k['koreksi_px'] = [round(u['pusat'][0] - wcx, 2), round(u['pusat'][1] - wcy, 2), round(u['tinggi'] - Ht, 2)]

    def susun(f, garis=False):
        if f < L:
            idx = 0
            for j, p in enumerate(potong):
                if p['mulai'] <= f:
                    idx = j
            ki = potong[idx]['kartu'] if potong else N - 1
            z = 1 + (dorong - 1) * _ease(f / max(1, L))
            putaran_ke = idx // N if potong else 0
            nyala = (potong[idx]['kartu'] + 1) if potong else N
        else:
            ki, idx = N - 1, len(potong)
            z = dorong
            t = (f - L) / fps
            if t < 0.27:
                z *= 1 + 0.06 * math.sin(math.pi * t / 0.27)   # denyut saat mendarat
            nyala = N
        S = pakai[ki][1]['skala'] * z
        a, sr = kartu_jendela(ki, S)
        kan = dasar.copy()
        kan.paste(Image.fromarray(a.astype(np.uint8)), (jx0, jy0), topeng)
        kan = kan.convert('RGBA')
        kan.alpha_composite(ovl_bingkai)
        d = ImageDraw.Draw(kan)
        if gaya['garis_progres'] and N > 1:
            gap = 8
            sw = (JW - gap * (N - 1)) / N
            y = jy0 + JH + 28
            for s in range(N):
                x0 = jx0 + s * (sw + gap)
                c = aksen if s < nyala else (255, 255, 255, 46)
                d.rounded_rectangle([x0, y, x0 + sw, y + 9], radius=4, fill=c)
        if f >= L:
            # siku pengunci menjepit kata
            t = (f - L) / fps
            k = 1 + 0.35 * (1 - _ease(t / 0.15))
            x0, y0, x1, y1 = sr
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            hw, hh = (x1 - x0) / 2 * k + 18, (y1 - y0) / 2 * k + 18
            L_ = 0.22 * Ht
            w_ = 8
            for sxn, syn in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                X, Y = mx + sxn * hw, my + syn * hh
                d.line([(X, Y), (X - sxn * L_, Y)], fill=aksen, width=w_)
                d.line([(X, Y), (X, Y - syn * L_)], fill=aksen, width=w_)
        if garis:
            g = (0, 200, 255, 200)
            Hs = Ht * z
            d.line([(jx0, cy), (jx0 + JW, cy)], fill=g, width=2)
            d.line([(cx, jy0), (cx, jy0 + JH)], fill=g, width=2)
            for yy in (cy - Hs / 2, cy + Hs / 2):
                d.line([(jx0, yy), (jx0 + JW, yy)], fill=(0, 200, 255, 110), width=1)
        return kan.convert('RGB')

    out = akar / 'hasil'
    out.mkdir(exist_ok=True)
    mp4 = out / f'{nama}.mp4'
    cek = out / f'{nama}-cek.mp4'
    tmp = out / f'.{nama}-tanpa-suara.mp4'
    tmpc = out / f'.{nama}-cek-tanpa-suara.mp4'

    def ffpipe(path):
        return subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{CW}x{CH}',
                                 '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '14',
                                 '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)], stdin=subprocess.PIPE)

    p1, p2 = ffpipe(tmp), ffpipe(tmpc)
    pertama = {}
    for f in range(total):
        fr = susun(f)
        p1.stdin.write(fr.tobytes())
        p2.stdin.write(susun(f, garis=True).tobytes())
        if f < L and potong:
            j = max(j for j, p in enumerate(potong) if p['mulai'] <= f)
            if potong[j]['mulai'] == f and potong[j]['kartu'] not in pertama:
                pertama[potong[j]['kartu']] = f
    for p in (p1, p2):
        p.stdin.close(); p.wait()
        if p.returncode != 0:
            gagal('ffmpeg gagal saat render')

    # tumpukan: semua kartu disejajarkan di skala sama, dirata-rata (kata tajam, sisanya berbayang)
    tumpuk = None
    for i in range(N):
        a, _ = kartu_jendela(i, pakai[i][1]['skala'])
        tumpuk = a if tumpuk is None else tumpuk + a
    Image.fromarray((tumpuk / N).astype(np.uint8)).save(folder_log / 'tumpuk.png')

    # bunyi: tik tiap potong + dentum saat mendarat
    wav = out / f'.{nama}.wav'
    sr_a = 48000
    n_samp = int(total / fps * sr_a) + sr_a // 2
    aud = np.zeros(n_samp, np.float32)
    if gaya['bunyi']:
        rng = np.random.default_rng(7)
        tt = np.arange(int(0.02 * sr_a)) / sr_a
        tik = (np.sin(2 * np.pi * 2400 * tt) * np.exp(-tt / 0.004) + 0.25 * rng.standard_normal(len(tt)) * np.exp(-tt / 0.0015)) * 0.22
        td = np.arange(int(0.6 * sr_a)) / sr_a
        fr_ = 72 - 30 * (1 - np.exp(-td / 0.12))
        dentum = np.sin(2 * np.pi * np.cumsum(fr_) / sr_a) * np.exp(-td / 0.22) * 0.75
        dentum[:len(tik)] += tik * 1.5
        for p in potong:
            i0 = int(p['mulai'] / fps * sr_a); aud[i0:i0 + len(tik)] += tik[:max(0, n_samp - i0)]
        i0 = int(L / fps * sr_a); aud[i0:i0 + len(dentum)] += dentum[:max(0, n_samp - i0)]
    aud = np.clip(aud, -0.95, 0.95)
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr_a)
        w.writeframes((aud * 32767).astype(np.int16).tobytes())
    for src, dst in ((tmp, mp4), (tmpc, cek)):
        r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(src), '-i', str(wav), '-map', '0:v', '-map', '1:a',
                            '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-t', f'{total / fps:.3f}', str(dst)])
        if r.returncode != 0:
            gagal('ffmpeg gagal saat menggabung bunyi')
        src.unlink()
    wav.unlink()
    return {'berkas': str(mp4.relative_to(akar)), 'cek': str(cek.relative_to(akar)), 'bingkai': total,
            'detik': round(total / fps, 3), 'pendaratan_bingkai': L, 'potong': potong, 'kartu_pertama': pertama,
            'urutan': [pakai[i][0].name for i in range(N)], 'jendela': [jx0, jy0, JW, JH]}


# ---------- periksa hasil (ukur ulang dari video jadi) ----------
def periksa(akar, r, kartu, gaya, folder_log):
    import numpy as np
    from PIL import Image
    CW, CH = gaya['ukuran']
    cx, cy = gaya['pusat_kata']
    Ht = float(gaya['tinggi_kata_px'])
    L = r['pendaratan_bingkai']
    dorong = float(gaya['dorong_akhir'])
    proc = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(akar / r['berkas']), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                          capture_output=True)
    raw = np.frombuffer(proc.stdout, np.uint8)
    nf = len(raw) // (CW * CH * 3)
    fr = raw[:nf * CW * CH * 3].reshape(nf, CH, CW, 3)
    pakai = [k for k in kartu if k['status'] == 'dipakai']
    geser, selisih, catatan = [], [], []
    per_kartu = {}
    jx0, jy0, JW, JH = r['jendela']
    for f in range(min(L, nf)):
        z = 1 + (dorong - 1) * _ease(f / max(1, L))
        Hs = Ht * z
        idx = max(j for j, p in enumerate(r['potong']) if p['mulai'] <= f) if r['potong'] else 0
        ki = r['potong'][idx]['kartu'] if r['potong'] else len(pakai) - 1
        k = pakai[ki]
        Ws = k['lebar'] * k['skala'] * z
        kk = [cx - Ws / 2, cy - Hs / 2, Ws, Hs]
        # ukur hanya di dalam stabilo (latar kuning), 3 px ke dalam dari tepinya
        st = [cx - Ws / 2 - 0.16 * Ht + 3, cy - Hs / 2 - 0.16 * Ht + 3, cx + Ws / 2 + 0.16 * Ht - 3, cy + Hs / 2 + 0.20 * Ht - 3]
        u = ukur_tinta(fr[f], kk, st)
        if u is None:
            catatan.append(f'bingkai {f}: kata tidak terukur'); continue
        dx, dy = u['pusat'][0] - cx, u['pusat'][1] - cy
        geser.append(math.hypot(dx, dy))
        selisih.append(abs(u['tinggi'] - Hs) / Hs * 100)
        pk = per_kartu.setdefault(pakai[ki]['berkas'], {'geser_maks_px': 0, 'dx': 0, 'dy': 0, 'selisih_tinggi_maks_persen': 0})
        if geser[-1] > pk['geser_maks_px']:
            pk.update(geser_maks_px=round(geser[-1], 2), dx=round(dx, 2), dy=round(dy, 2))
        pk['selisih_tinggi_maks_persen'] = max(pk['selisih_tinggi_maks_persen'], round(selisih[-1], 2))
    # terang latar (median jendela = latar kartu) menentukan kedip antarkartu; rata-rata ikut teks, jadi hanya dicatat
    terang, rata = [], []
    for ki, f in sorted(r['kartu_pertama'].items()):
        a = fr[f, jy0:jy0 + JH, jx0:jx0 + JW].astype(np.float32).mean(-1)
        terang.append(float(np.median(a))); rata.append(float(a.mean()))
    med = float(np.median(terang)) if terang else 0
    dev_terang = max(abs(t - med) / med * 100 for t in terang) if terang else 0
    medr = float(np.median(rata)) if rata else 0
    dev_rata = max(abs(t - medr) / medr * 100 for t in rata) if rata else 0
    # OCR ulang satu bingkai per kartu: kata yang benar harus ada di tengah
    (folder_log / 'periksa').mkdir(parents=True, exist_ok=True)
    paths = []
    for ki, f in sorted(r['kartu_pertama'].items()):
        p = folder_log / 'periksa' / f'kartu-{ki + 1:02d}-bingkai-{f:03d}.png'
        Image.fromarray(fr[min(f + 1, nf - 1)]).save(p)
        paths.append(p)
    salah = []
    if paths:
        res = ocr(paths, gaya['kata'])
        for p, ro in zip(paths, res):
            ada = False
            for b in (ro.get('baris') or []):
                for t in b['temu']:
                    x, y, w, h = kotak_px(t['kotak'], CW, CH)
                    if abs(x + w / 2 - cx) < 60 and abs(y + h / 2 - cy) < 60:
                        ada = True
            if not ada:
                salah.append(p.name)
    # lembar hasil: bingkai pertama tiap kartu + bingkai mendarat
    thumbs = [Image.fromarray(fr[min(f + 1, nf - 1)]).resize((CW // 4, CH // 4)) for _, f in sorted(r['kartu_pertama'].items())]
    thumbs.append(Image.fromarray(fr[min(L + 8, nf - 1)]).resize((CW // 4, CH // 4)))
    kol = 7
    rows = math.ceil(len(thumbs) / kol)
    sheet = Image.new('RGB', (kol * CW // 4, rows * CH // 4), (40, 40, 40))
    for i, t in enumerate(thumbs):
        sheet.paste(t, ((i % kol) * CW // 4, (i // kol) * CH // 4))
    sheet.save(folder_log / 'lembar-hasil.png')
    return {
        'geser_maks_px': round(max(geser), 2) if geser else None,
        'geser_rata_px': round(float(np.mean(geser)), 2) if geser else None,
        'selisih_tinggi_maks_persen': round(max(selisih), 2) if selisih else None,
        'beda_terang_maks_persen': round(dev_terang, 2),
        'beda_rata_terang_maks_persen': round(dev_rata, 2),
        'kartu_kata_salah': salah,
        'bingkai_diukur': len(geser),
        'per_kartu': per_kartu,
        'catatan': catatan[:10],
    }


# ---------- perintah ----------
def cmd_kata_bersama(a, akar):
    gaya = muat_gaya(akar)
    fs = daftar_gambar(akar / gaya['folder_screenshot'])
    res = ocr(fs)
    hitung = {}
    for ro in res:
        kata = set()
        for b in (ro.get('baris') or []):
            for w in re.findall(r'[^\W\d_]{4,}', b['teks']):
                kata.add(w.lower())
        for w in kata:
            hitung[w] = hitung.get(w, 0) + 1
    calon = sorted([(n, w) for w, n in hitung.items() if n >= max(2, 0.8 * len(fs))], reverse=True)
    log(f'{len(fs)} screenshot. Kata yang ada di hampir semua screenshot:')
    for n, w in calon[:10]:
        log(f'  {w}  ({n}/{len(fs)})')
    if not calon:
        log('  (tidak ada) - tanya pengguna kata mana yang mau dikunci')


def cmd_buat(a, akar):
    t0 = time.time()
    gaya = muat_gaya(akar)
    kata = a.kata or gaya.get('kata')
    if not kata:
        gagal('kata belum ditentukan. Jalankan "kata-bersama" atau tanya pengguna.')
    gaya['kata'] = kata
    folder = akar / (a.folder or gaya['folder_screenshot'])
    fs = daftar_gambar(folder)
    nama = a.nama or ('match-cut-' + re.sub(r'[^a-z0-9]+', '-', kata.lower()).strip('-'))
    folder_log = akar / 'hasil' / 'log'
    folder_log.mkdir(parents=True, exist_ok=True)
    log(f'{len(fs)} screenshot di {folder.name}/, kata "{kata}"')
    kartu = deteksi(fs, kata, gaya, folder_log)
    t1 = time.time()
    pakai = [k for k in kartu if k['status'] == 'dipakai']
    for k in kartu:
        if k['status'] != 'dipakai':
            peringatan(f'{k["berkas"]} tidak dipakai: {k["alasan"]}')
        elif k.get('posisi') != 'tengah baris':
            log(f'  catatan: {k["berkas"]}: kata di {k["posisi"]} (kiri/kanan kata akan banyak kosong)')
    if len(pakai) < 3:
        gagal(f'hanya {len(pakai)} screenshot yang bisa dipakai (minimal 3).')
    log(f'{len(pakai)} dipakai, {len(kartu) - len(pakai)} ditolak. Render...')
    r = render(fs, kartu, gaya, akar, nama, folder_log)
    t2 = time.time()
    cek = periksa(akar, r, kartu, gaya, folder_log)
    t3 = time.time()
    lap = {
        'kata': kata, 'gaya': {k: v for k, v in gaya.items()}, 'kartu': kartu, 'render': r, 'periksa': cek,
        'waktu': {'mulai': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t0)),
                  'deteksi_dtk': round(t1 - t0, 1), 'render_dtk': round(t2 - t1, 1), 'periksa_dtk': round(t3 - t2, 1),
                  'total_dtk': round(t3 - t0, 1)},
    }
    json.dump(lap, open(folder_log / 'laporan.json', 'w'), ensure_ascii=False, indent=1,
              default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    log(f'HASIL  {r["berkas"]}  ({r["detik"]} dtk, {len(pakai)} kartu, mendarat di dtk {r["pendaratan_bingkai"] / gaya["fps"]:.2f})')
    log(f'CEK    {r["cek"]}  (versi garis bantu)')
    log(f'UKUR   geser kata maks {cek["geser_maks_px"]} px · beda tinggi maks {cek["selisih_tinggi_maks_persen"]}% · '
        f'beda terang latar antarkartu maks {cek["beda_terang_maks_persen"]}% · kata salah {len(cek["kartu_kata_salah"])}')
    log(f'LEMBAR hasil/log/lembar-deteksi.png · hasil/log/lembar-hasil.png · hasil/log/tumpuk.png')
    if cek['geser_maks_px'] is None or cek['geser_maks_px'] > 3:
        peringatan(f'kata bergeser {cek["geser_maks_px"]} px (batas 3 px). Buka lembar-deteksi, cek kotak kuning tiap screenshot.')
    if cek['selisih_tinggi_maks_persen'] is None or cek['selisih_tinggi_maks_persen'] > 3:
        peringatan(f'tinggi kata beda {cek["selisih_tinggi_maks_persen"]}% (batas 3%).')
    if cek['beda_terang_maks_persen'] > 5:
        peringatan(f'terang latar antarkartu beda {cek["beda_terang_maks_persen"]}% (batas 5%). Pakai screenshot berlatar putih/terang semua.')
    if cek['kartu_kata_salah']:
        peringatan(f'kata tidak terbaca di tengah pada: {", ".join(cek["kartu_kata_salah"])}')
    if cek['catatan']:
        peringatan('; '.join(cek['catatan']))


def main():
    ap = argparse.ArgumentParser(description='Match cut satu kata di banyak screenshot judul')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('cek')
    sub.add_parser('kata-bersama')
    b = sub.add_parser('buat')
    b.add_argument('--kata')
    b.add_argument('--folder', help='folder screenshot (bawaan: screenshot)')
    b.add_argument('--nama', help='nama berkas hasil tanpa .mp4')
    a = ap.parse_args()
    akar = Path.cwd()
    {'cek': cmd_cek, 'kata-bersama': cmd_kata_bersama, 'buat': cmd_buat}[a.cmd](a, akar)


if __name__ == '__main__':
    main()
