#!/usr/bin/env python3
"""bedah3d.py: render animasi "bedah benda" 3D isometrik dari berkas adegan JSON.

Benda tampil utuh, lalu bagian-bagiannya terlepas satu per satu (berlabel),
ditahan sebentar, lalu menyatu lagi. Keluaran: MP4 9:16 (atau PNG transparan).

Butuh: Python 3.9+, numpy, Pillow, ffmpeg (di PATH).
    pip install numpy pillow

Pakai:
    python3 bedah3d.py adegan.json                  # render penuh -> hasil/<nama>.mp4
    python3 bedah3d.py adegan.json --pratinjau      # cepat, setengah ukuran
    python3 bedah3d.py adegan.json --lembar         # lembar kontak 12 bingkai saja
    python3 bedah3d.py adegan.json --diam 2.5       # satu gambar di detik 2,5
    python3 bedah3d.py adegan.json --transparan     # urutan PNG berlatar transparan

Ditulis dari nol untuk series "AI Jadi Editor". Lisensi: lihat LISENSI.md di folder utama.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:
    sys.exit("Butuh numpy dan Pillow. Jalankan: pip install numpy pillow")

# ----------------------------------------------------------------- bawaan
BAWAAN = {
    "kanvas": {"lebar": 1080, "tinggi": 1920, "fps": 30, "area": [200, 1320]},
    "gaya": {"latar": ["#F3EFE6", "#E3DDD0"], "aksen": "#E8572A", "garis": "#23262B",
             "huruf": None, "ukuran_huruf": 46, "tebal_garis": 2.0},
    "kamera": {"arah": 40, "tinggi": 32, "putar": 18, "dorong": 1.05, "isi": 0.62, "ikut": 0.6},
    "waktu": {"utuh_awal": 0.8, "gerak": 0.7, "jeda": 0.9, "tahan": 2.2,
              "menyatu": 1.1, "utuh_akhir": 0.9},
}


def gabung(dasar, tambahan):
    hasil = dict(dasar)
    for k, v in (tambahan or {}).items():
        if isinstance(v, dict) and isinstance(hasil.get(k), dict):
            hasil[k] = gabung(hasil[k], v)
        else:
            hasil[k] = v
    return hasil


def warna(hex_atau_list):
    if isinstance(hex_atau_list, (list, tuple)):
        return np.array(hex_atau_list[:3], dtype=np.float32) / 255.0
    h = str(hex_atau_list).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(f"warna tidak dikenali: {hex_atau_list}")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


# ----------------------------------------------------------------- geometri
# Tiap bentuk -> (V: (T,3,3) titik segitiga, N: (T,3,3) normal per titik)

def _ekstrusi(poli, z0, z1, ambang_halus=35.0):
    """Ekstrusi poligon 2D (urut berlawanan jarum jam) dari z0 ke z1."""
    poli = np.asarray(poli, dtype=np.float64)
    n = len(poli)
    # normal tepi (keluar) untuk tiap sisi i -> i+1
    tepi = np.roll(poli, -1, axis=0) - poli
    nt = np.stack([tepi[:, 1], -tepi[:, 0]], axis=1)
    nt /= np.linalg.norm(nt, axis=1, keepdims=True) + 1e-12
    cos_ambang = math.cos(math.radians(ambang_halus))
    V, N = [], []
    for i in range(n):
        j = (i + 1) % n
        a, b = poli[i], poli[j]
        # normal di ujung a: halus bila sisi sebelumnya hampir sejajar
        prev = nt[i - 1]
        nxt = nt[j]
        na = nt[i] + prev if np.dot(nt[i], prev) > cos_ambang else nt[i]
        nb = nt[i] + nxt if np.dot(nt[i], nxt) > cos_ambang else nt[i]
        na = na / (np.linalg.norm(na) + 1e-12)
        nb = nb / (np.linalg.norm(nb) + 1e-12)
        p = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
        q = [(na[0], na[1], 0), (nb[0], nb[1], 0), (nb[0], nb[1], 0), (na[0], na[1], 0)]
        V += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
        N += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    for tri in _segitiga_poligon(poli):
        a, b, c = (poli[k] for k in tri)
        V.append([(a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1)])
        N.append([(0, 0, 1)] * 3)
        V.append([(a[0], a[1], z0), (c[0], c[1], z0), (b[0], b[1], z0)])
        N.append([(0, 0, -1)] * 3)
    return np.array(V, dtype=np.float64), np.array(N, dtype=np.float64)


def _segitiga_poligon(poli):
    """Ear clipping sederhana untuk poligon sederhana (boleh cekung)."""
    idx = list(range(len(poli)))
    luas = 0.0
    for i in range(len(poli)):
        x1, y1 = poli[i]
        x2, y2 = poli[(i + 1) % len(poli)]
        luas += x1 * y2 - x2 * y1
    if luas < 0:
        idx.reverse()
    hasil = []
    pengaman = 0
    while len(idx) > 3 and pengaman < 10000:
        pengaman += 1
        ketemu = False
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poli[i0], poli[i1], poli[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12:
                continue
            ada_di_dalam = False
            for j in idx:
                if j in (i0, i1, i2):
                    continue
                if _titik_dalam_segitiga(poli[j], a, b, c):
                    ada_di_dalam = True
                    break
            if ada_di_dalam:
                continue
            hasil.append((i0, i1, i2))
            idx.pop(k)
            ketemu = True
            break
        if not ketemu:
            break
    if len(idx) == 3:
        hasil.append(tuple(idx))
    return hasil


def _titik_dalam_segitiga(p, a, b, c):
    def s(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = s(p, a, b), s(p, b, c), s(p, c, a)
    neg = d1 < 0 or d2 < 0 or d3 < 0
    pos = d1 > 0 or d2 > 0 or d3 > 0
    return not (neg and pos)


def _persegi_bulat(lx, ly, r, seg=6):
    r = max(0.0, min(r, lx / 2 - 1e-6, ly / 2 - 1e-6))
    if r <= 1e-6:
        return [(-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2)]
    pts = []
    pusat = [(lx / 2 - r, -ly / 2 + r, -90), (lx / 2 - r, ly / 2 - r, 0),
             (-lx / 2 + r, ly / 2 - r, 90), (-lx / 2 + r, -ly / 2 + r, 180)]
    for cx, cy, a0 in pusat:
        for s in range(seg + 1):
            a = math.radians(a0 + 90 * s / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _putaran(profil, segmen=48, ambang_halus=35.0):
    """Putar profil [[jari, z], ...] (dari bawah ke atas) mengelilingi sumbu z."""
    prof = np.asarray(profil, dtype=np.float64)
    m = len(prof)
    # normal 2D tiap ruas profil (keluar)
    ruas = np.diff(prof, axis=0)
    nr = np.stack([ruas[:, 1], -ruas[:, 0]], axis=1)
    nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-12
    cos_ambang = math.cos(math.radians(ambang_halus))
    sud = np.linspace(0, 2 * math.pi, segmen + 1)
    V, N = [], []
    for k in range(m - 1):
        n_bawah = nr[k]
        n_atas = nr[k]
        if k > 0 and np.dot(nr[k], nr[k - 1]) > cos_ambang:
            n_bawah = (nr[k] + nr[k - 1]); n_bawah /= np.linalg.norm(n_bawah) + 1e-12
        if k < m - 2 and np.dot(nr[k], nr[k + 1]) > cos_ambang:
            n_atas = (nr[k] + nr[k + 1]); n_atas /= np.linalg.norm(n_atas) + 1e-12
        (r0, z0), (r1, z1) = prof[k], prof[k + 1]
        for s in range(segmen):
            a, b = sud[s], sud[s + 1]
            ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
            p00 = (r0 * ca, r0 * sa, z0); p01 = (r0 * cb, r0 * sb, z0)
            p10 = (r1 * ca, r1 * sa, z1); p11 = (r1 * cb, r1 * sb, z1)
            q00 = (n_bawah[0] * ca, n_bawah[0] * sa, n_bawah[1])
            q01 = (n_bawah[0] * cb, n_bawah[0] * sb, n_bawah[1])
            q10 = (n_atas[0] * ca, n_atas[0] * sa, n_atas[1])
            q11 = (n_atas[0] * cb, n_atas[0] * sb, n_atas[1])
            if r0 > 1e-9:
                V.append([p00, p01, p11]); N.append([q00, q01, q11])
            if r1 > 1e-9:
                V.append([p00, p11, p10]); N.append([q00, q11, q10])
    # tutup bawah/atas bila profil tidak mulai/berakhir di sumbu
    for (r, z), arah in ((prof[0], -1), (prof[-1], 1)):
        if r > 1e-9:
            for s in range(segmen):
                a, b = sud[s], sud[s + 1]
                p0 = (0, 0, z); pa = (r * math.cos(a), r * math.sin(a), z)
                pb = (r * math.cos(b), r * math.sin(b), z)
                V.append([p0, pa, pb] if arah > 0 else [p0, pb, pa])
                N.append([(0, 0, arah)] * 3)
    return np.array(V, dtype=np.float64), np.array(N, dtype=np.float64)


def _matriks_putar(derajat):
    rx, ry, rz = (math.radians(d) for d in derajat)
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def bangun_bentuk(b, nama_bagian):
    jenis = b.get("jenis")
    try:
        if jenis == "kotak":
            lx, ly, lz = b["ukuran"]
            poli = _persegi_bulat(lx, ly, float(b.get("sudut", 0)))
            V, N = _ekstrusi(poli, -lz / 2, lz / 2)
        elif jenis in ("silinder", "tabung"):
            r = float(b["jari"]); t = float(b["tinggi"])
            r2 = float(b.get("jari_atas", r))
            V, N = _putaran([[0, -t / 2], [r, -t / 2], [r2, t / 2], [0, t / 2]], int(b.get("segmen", 48)))
        elif jenis == "putaran":
            V, N = _putaran(b["profil"], int(b.get("segmen", 48)))
        elif jenis == "bola":
            r = float(b["jari"]); n = 14
            prof = [[r * math.sin(math.pi * i / n), -r * math.cos(math.pi * i / n)] for i in range(n + 1)]
            V, N = _putaran(prof, int(b.get("segmen", 40)), ambang_halus=89)
            sk = np.array(b.get("skala", [1, 1, 1]), dtype=np.float64)
            V = V * sk
            N = N / sk
            N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-12
        elif jenis == "prisma":
            t = float(b["tinggi"])
            V, N = _ekstrusi(b["titik"], -t / 2, t / 2)
        else:
            raise ValueError(f"jenis bentuk tidak dikenal: {jenis!r} (pakai kotak, silinder, putaran, bola, prisma)")
    except KeyError as e:
        raise ValueError(f"bentuk '{jenis}' di bagian '{nama_bagian}' kurang kunci {e}") from None
    sumbu = b.get("sumbu", "z")
    if sumbu == "x":
        R0 = _matriks_putar([0, 90, 0])
    elif sumbu == "y":
        R0 = _matriks_putar([-90, 0, 0])
    else:
        R0 = np.eye(3)
    R = _matriks_putar(b.get("putar", [0, 0, 0])) @ R0
    V = V @ R.T + np.array(b.get("pusat", [0, 0, 0]), dtype=np.float64)
    N = N @ R.T
    return V, N


# ----------------------------------------------------------------- adegan
class Adegan:
    def __init__(self, data):
        self.d = gabung(BAWAAN, {k: data.get(k) for k in ("kanvas", "gaya", "kamera", "waktu") if k in data})
        self.judul = data.get("judul", "adegan")
        bagian = data.get("bagian")
        if not bagian:
            raise ValueError("adegan tidak punya 'bagian'")
        g = self.d["gaya"]
        if not g.get("latar") or not g.get("aksen"):
            raise ValueError("isi gaya.latar (2 warna) dan gaya.aksen dulu")
        self.bagian = []
        tris_v, tris_n, tris_c, tris_k, tris_s, tris_b, tris_a = [], [], [], [], [], [], []
        id_bentuk = 0
        for bi, p in enumerate(bagian):
            nama = p.get("id") or f"bagian{bi + 1}"
            w_bagian = p.get("warna", "#C9CDD2")
            if not p.get("bentuk"):
                raise ValueError(f"bagian '{nama}' tidak punya 'bentuk'")
            pusat_bentuk = []
            for b in p["bentuk"]:
                V, N = bangun_bentuk(b, nama)
                T = len(V)
                tris_v.append(V); tris_n.append(N)
                tris_c.append(np.repeat(warna(b.get("warna", w_bagian))[None], T, axis=0))
                tris_k.append(np.full(T, float(b.get("kilap", p.get("kilap", 0.25)))))
                tris_s.append(np.full(T, id_bentuk))
                tris_b.append(np.full(T, bi))
                tris_a.append(np.full(T, float(b.get("tembus", p.get("tembus", 1.0)))))
                pusat_bentuk.append(V.reshape(-1, 3).mean(axis=0))
                id_bentuk += 1
            langkah = p.get("langkah", bi + 1)
            self.bagian.append({
                "id": nama, "label": p.get("label", ""), "langkah": int(langkah),
                "lepas": np.array(p.get("lepas", [0, 0, 0]), dtype=np.float64),
                "pusat": np.mean(pusat_bentuk, axis=0),
            })
        self.V = np.concatenate(tris_v); self.N = np.concatenate(tris_n)
        self.C = np.concatenate(tris_c); self.K = np.concatenate(tris_k)
        self.S = np.concatenate(tris_s); self.B = np.concatenate(tris_b); self.A = np.concatenate(tris_a)
        self.N /= np.linalg.norm(self.N, axis=2, keepdims=True) + 1e-12
        self.lantai = float(self.V[..., 2].min())
        self._jadwal(data)

    # ---- waktu
    def _jadwal(self, data):
        w = self.d["waktu"]
        for b in self.bagian:
            if not np.any(b["lepas"]):
                b["langkah"] = 0  # bagian yang diam tidak jadi langkah
        urut = sorted({b["langkah"] for b in self.bagian if b["langkah"] > 0})
        if not urut:
            raise ValueError("tidak ada bagian yang punya 'lepas'; minimal satu bagian harus bergerak")
        detik_langkah = data.get("langkah_detik")  # opsional: durasi tiap langkah (ikut narasi)
        if detik_langkah is not None and len(detik_langkah) != len(urut):
            raise ValueError(f"langkah_detik berisi {len(detik_langkah)} angka, padahal ada {len(urut)} langkah")
        t = float(w["utuh_awal"])
        self.mulai = {}
        durasi_langkah = []
        for i, L in enumerate(urut):
            self.mulai[L] = t
            d = float(detik_langkah[i]) if detik_langkah else float(w["jeda"])
            durasi_langkah.append(d)
            t += d
        terakhir = self.mulai[urut[-1]]
        self.mulai_tahan = terakhir + max(float(w["gerak"]), durasi_langkah[-1] if detik_langkah else float(w["gerak"]))
        self.mulai_menyatu = self.mulai_tahan + w["tahan"]
        self.selesai_menyatu = self.mulai_menyatu + w["menyatu"]
        self.durasi = self.selesai_menyatu + w["utuh_akhir"]
        self.urut_langkah = urut

    def geser(self, t):
        """Faktor lepas tiap bagian (0 utuh .. 1 terlepas penuh)."""
        w = self.d["waktu"]
        n = len(self.urut_langkah)
        f = np.zeros(len(self.bagian))
        for i, b in enumerate(self.bagian):
            if b["langkah"] == 0:
                continue
            t0 = self.mulai[b["langkah"]]
            u = (t - t0) / w["gerak"]
            v = _ease_out_back(min(max(u, 0.0), 1.0)) if u > 0 else 0.0
            if t >= self.mulai_menyatu:
                k = self.urut_langkah.index(b["langkah"])
                # menyatu: urutan terbalik, saling susul
                tunda = (n - 1 - k) / max(n, 1) * w["menyatu"] * 0.45
                d = w["menyatu"] * 0.55
                u2 = (t - self.mulai_menyatu - tunda) / d
                v = 1.0 - _ease_in_out(min(max(u2, 0.0), 1.0))
            f[i] = v
        return f

    def langkah_aktif(self, t):
        aktif = None
        for L in self.urut_langkah:
            if self.mulai[L] <= t < self.mulai_tahan + 0.25:
                aktif = L
        return aktif if t < self.mulai_menyatu else None


def _ease_out_back(u, s=1.15):
    u -= 1
    return u * u * ((s + 1) * u + s) + 1


def _ease_in_out(u):
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


# ----------------------------------------------------------------- kamera & render
class Perender:
    def __init__(self, ad, pratinjau=False, transparan=False):
        self.ad = ad
        k = ad.d["kanvas"]
        self.W, self.H = int(k["lebar"]), int(k["tinggi"])
        self.skala_keluar = 0.5 if pratinjau else 1.0
        self.ss = 1 if pratinjau else 2
        self.Wo, self.Ho = int(self.W * self.skala_keluar), int(self.H * self.skala_keluar)
        self.W2, self.H2 = self.Wo * self.ss, self.Ho * self.ss
        self.transparan = transparan
        g = ad.d["gaya"]
        self.aksen = warna(g["aksen"]); self.garis = warna(g["garis"])
        self.font = self._font(int(g["ukuran_huruf"] * self.skala_keluar * self.ss), g.get("huruf"))
        self.latar = self._latar()
        self._sisi = {}
        self._pasang_skala()

    def _font(self, ukuran, jalur):
        if jalur:
            try:
                return ImageFont.truetype(os.path.expanduser(jalur), ukuran)
            except OSError:
                print(f"[peringatan] huruf {jalur} tidak bisa dibuka, pakai huruf bawaan", file=sys.stderr)
        try:
            return ImageFont.load_default(size=ukuran)
        except TypeError:
            sys.exit("Pillow terlalu lama. Jalankan: pip install -U pillow")

    def _latar(self):
        g = self.ad.d["gaya"]
        c1, c2 = warna(g["latar"][0]), warna(g["latar"][1] if len(g["latar"]) > 1 else g["latar"][0])
        y = np.linspace(0, 1, self.H2, dtype=np.float32)[:, None, None]
        x = np.linspace(-1, 1, self.W2, dtype=np.float32)[None, :, None]
        yy = np.linspace(-1, 1, self.H2, dtype=np.float32)[:, None, None]
        img = c1 * (1 - y) + c2 * y
        vin = 1 - 0.10 * np.clip((x ** 2 * 0.6 + yy ** 2 * 0.4), 0, 1)
        img = img * vin
        rng = np.random.default_rng(7)
        img = img + (rng.standard_normal((self.H2, self.W2, 1)).astype(np.float32) * 0.008)
        return np.clip(img, 0, 1).astype(np.float32)

    def basis(self, t):
        km = self.ad.d["kamera"]
        prog = min(max(t / max(self.ad.durasi, 1e-6), 0), 1)
        arah = math.radians(km["arah"] + km["putar"] * (_ease_in_out(prog) - 0.5))
        tinggi = math.radians(km["tinggi"])
        ke_kamera = np.array([math.cos(tinggi) * math.cos(arah), math.cos(tinggi) * math.sin(arah), math.sin(tinggi)])
        kanan = np.cross(np.array([0, 0, 1.0]), ke_kamera); kanan /= np.linalg.norm(kanan)
        atas = np.cross(ke_kamera, kanan)
        dorong = 1 + (km["dorong"] - 1) * _ease_in_out(prog)
        return kanan, atas, ke_kamera, dorong

    def _posisi(self, t):
        f = self.ad.geser(t)
        geser_bagian = f[:, None] * np.array([b["lepas"] for b in self.ad.bagian])
        return self.ad.V + geser_bagian[self.ad.B][:, None, :], f

    def _pasang_skala(self):
        """Skala dan pusat kamera per waktu. Benda selalu muat (termasuk saat terlepas penuh).
        kamera.ikut (0..1): 0 = jarak kamera tetap sepanjang video; makin besar, kamera makin
        mendekat saat benda masih utuh dan mundur pelan saat bagian-bagiannya terlepas."""
        k = self.ad.d["kanvas"]; km = self.ad.d["kamera"]
        atas_area, bawah_area = k["area"]
        lebar_maks = km["isi"] * self.W
        tinggi_maks = (bawah_area - atas_area)
        ikut = float(min(max(km.get("ikut", 0.0), 0.0), 1.0))
        n = max(int(self.ad.durasi * 30) + 1, 2)
        ts = np.linspace(0, self.ad.durasi, n)
        kotak = np.zeros((n, 4))
        for j, t in enumerate(ts):
            kanan, atas, _, dorong = self.basis(t)
            P, _ = self._posisi(t)
            P = P.reshape(-1, 3)
            sx, sy = P @ kanan * dorong, P @ atas * dorong
            kotak[j] = (sx.min(), sx.max(), sy.min(), sy.max())
        minx, maxx = kotak[:, 0].min(), kotak[:, 1].max()
        miny, maxy = kotak[:, 2].min(), kotak[:, 3].max()
        s_glob = min(lebar_maks / max(maxx - minx, 1e-6), tinggi_maks / max(maxy - miny, 1e-6))
        lebar = np.maximum(kotak[:, 1] - kotak[:, 0], 1e-6)
        tinggi = np.maximum(kotak[:, 3] - kotak[:, 2], 1e-6)
        s_bingkai = np.minimum(lebar_maks / lebar, tinggi_maks / tinggi)
        s_t = s_glob + ikut * (s_bingkai - s_glob)
        cx_t = (minx + maxx) / 2 + ikut * ((kotak[:, 0] + kotak[:, 1]) / 2 - (minx + maxx) / 2)
        cy_t = (miny + maxy) / 2 + ikut * ((kotak[:, 2] + kotak[:, 3]) / 2 - (miny + maxy) / 2)
        if ikut > 0:
            r = 6  # ±0,2 dtk: kecilkan dulu (min), lalu haluskan (rata-rata) -> tidak pernah lebih besar dari yang muat
            pad = lambda a: np.concatenate([np.full(r, a[0]), a, np.full(r, a[-1])])
            jendela = lambda a, fn: np.array([fn(a[i:i + 2 * r + 1]) for i in range(len(a) - 2 * r)])
            s_t = jendela(pad(jendela(pad(s_t), np.min)), np.mean)
            cx_t = jendela(pad(cx_t), np.mean); cy_t = jendela(pad(cy_t), np.mean)
        sk = self.skala_keluar * self.ss
        self._kam_t = ts
        self._kam_s = s_t * sk
        self._kam_cx = (self.W2 / 2) - cx_t * self._kam_s
        self._kam_cy = (atas_area + bawah_area) / 2 * sk + cy_t * self._kam_s
        self._kamera_pada(0.0)

    def _kamera_pada(self, t):
        self.skala = float(np.interp(t, self._kam_t, self._kam_s))
        self.cx = float(np.interp(t, self._kam_t, self._kam_cx))
        self.cy = float(np.interp(t, self._kam_t, self._kam_cy))

    def proyeksi(self, P, kanan, atas, ke_kamera, dorong):
        x = self.cx + (P @ kanan) * dorong * self.skala
        y = self.cy - (P @ atas) * dorong * self.skala
        z = (P @ ke_kamera) * self.skala
        return x, y, z

    def bingkai(self, t, catat=None):
        ad = self.ad
        self._kamera_pada(t)
        kanan, atas, ke_kamera, dorong = self.basis(t)
        P, f = self._posisi(t)
        X, Y, Z = self.proyeksi(P, kanan, atas, ke_kamera, dorong)
        # buang muka membelakangi kamera
        e1 = np.stack([X[:, 1] - X[:, 0], Y[:, 1] - Y[:, 0]], 1)
        e2 = np.stack([X[:, 2] - X[:, 0], Y[:, 2] - Y[:, 0]], 1)
        luas = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        n_geo = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        n_rata = ad.N.mean(axis=1)
        balik = (n_geo * n_rata).sum(1) < 0
        n_geo[balik] *= -1
        hadap = (n_geo @ ke_kamera) > 1e-9
        legap = ad.A >= 0.999
        # hitung hanya di kotak yang memuat benda
        rx0 = max(int(math.floor(X.min())) - 6, 0); rx1 = min(int(math.ceil(X.max())) + 6, self.W2)
        ry0 = max(int(math.floor(Y.min())) - 6, 0); ry1 = min(int(math.ceil(Y.max())) + 6, self.H2)
        kanvas_penuh = self.latar.copy()
        self._bayangan(kanvas_penuh, P, legap, kanan, atas, ke_kamera, dorong)
        alfa_penuh = np.zeros((self.H2, self.W2), dtype=np.float32)
        kotak_benda = (float(X.min()), float(X.max()), float(Y.min()), float(Y.max()))
        if rx1 <= rx0 or ry1 <= ry0:
            rx0, rx1, ry0, ry1 = 0, 1, 0, 1
        X = X - rx0; Y = Y - ry0
        H2, W2 = ry1 - ry0, rx1 - rx0
        self._wr, self._hr = W2, H2
        zbuf = np.full((H2, W2), -np.inf, dtype=np.float32)
        tid = np.full((H2, W2), -1, dtype=np.int32)
        bb1 = np.zeros((H2, W2), dtype=np.float32); bb2 = np.zeros((H2, W2), dtype=np.float32)
        xs = np.arange(W2, dtype=np.float32) + 0.5
        ys = np.arange(H2, dtype=np.float32) + 0.5
        for i in np.nonzero(hadap & legap & (np.abs(luas) > 1e-9))[0]:
            self._raster(i, X[i], Y[i], Z[i], luas[i], xs, ys, zbuf, tid, bb1, bb2)
        kanvas = kanvas_penuh[ry0:ry1, rx0:rx1]
        alfa = alfa_penuh[ry0:ry1, rx0:rx1]
        m = tid >= 0
        if m.any():
            T = tid[m]
            b1 = bb1[m][:, None]; b2 = bb2[m][:, None]; b0 = 1 - b1 - b2
            Nn = b0 * ad.N[T, 0] + b1 * ad.N[T, 1] + b2 * ad.N[T, 2]
            Nn /= np.linalg.norm(Nn, axis=1, keepdims=True) + 1e-9
            warna_px = self._warnai(Nn, ad.C[T], ad.K[T], kanan, atas, ke_kamera)
            kanvas[m] = warna_px
            alfa[m] = 1
            nbuf = np.zeros((H2, W2, 3), dtype=np.float32); nbuf[m] = Nn
            self._garis(kanvas, alfa, tid, nbuf, zbuf, t)
        # bentuk tembus (kaca/cairan), belakang dulu
        idx_tembus = np.nonzero(hadap & ~legap & (np.abs(luas) > 1e-9))[0]
        if len(idx_tembus):
            urut = idx_tembus[np.argsort(Z[idx_tembus].mean(1))]
            for i in urut:
                self._raster_tembus(i, X[i], Y[i], Z[i], luas[i], xs, ys, zbuf, kanvas, alfa, kanan, atas, ke_kamera)
        img = Image.fromarray((np.clip(kanvas_penuh, 0, 1) * 255).astype(np.uint8))
        if self.transparan:
            img.putalpha(Image.fromarray((alfa_penuh * 255).astype(np.uint8)))
        self._label(img, f, t, kanan, atas, ke_kamera, dorong, catat, kotak_benda, alfa_penuh)
        if self.ss > 1:
            img = img.reduce(self.ss)
        return img

    def _raster(self, i, X, Y, Z, luas, xs, ys, zbuf, tid, bb1, bb2):
        x0, x1, x2 = X; y0, y1, y2 = Y
        xa = max(int(math.floor(min(X))), 0); xb = min(int(math.ceil(max(X))) + 1, self._wr)
        ya = max(int(math.floor(min(Y))), 0); yb = min(int(math.ceil(max(Y))) + 1, self._hr)
        if xa >= xb or ya >= yb:
            return
        px = xs[xa:xb][None, :]; py = ys[ya:yb][:, None]
        l1 = ((px - x0) * (y2 - y0) - (py - y0) * (x2 - x0)) / luas
        l2 = ((x1 - x0) * (py - y0) - (y1 - y0) * (px - x0)) / luas
        l0 = 1 - l1 - l2
        eps = -1e-3
        dalam = (l0 >= eps) & (l1 >= eps) & (l2 >= eps)
        if not dalam.any():
            return
        z = Z[0] * l0 + Z[1] * l1 + Z[2] * l2
        sub = zbuf[ya:yb, xa:xb]
        mm = dalam & (z > sub)
        sub[mm] = z[mm]
        tid[ya:yb, xa:xb][mm] = i
        bb1[ya:yb, xa:xb][mm] = l1[mm]
        bb2[ya:yb, xa:xb][mm] = l2[mm]

    def _raster_tembus(self, i, X, Y, Z, luas, xs, ys, zbuf, kanvas, alfa, kanan, atas, ke_kamera):
        ad = self.ad
        x0, x1, x2 = X; y0, y1, y2 = Y
        xa = max(int(math.floor(min(X))), 0); xb = min(int(math.ceil(max(X))) + 1, self._wr)
        ya = max(int(math.floor(min(Y))), 0); yb = min(int(math.ceil(max(Y))) + 1, self._hr)
        if xa >= xb or ya >= yb:
            return
        px = xs[xa:xb][None, :]; py = ys[ya:yb][:, None]
        l1 = ((px - x0) * (y2 - y0) - (py - y0) * (x2 - x0)) / luas
        l2 = ((x1 - x0) * (py - y0) - (y1 - y0) * (px - x0)) / luas
        l0 = 1 - l1 - l2
        dalam = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
        z = Z[0] * l0 + Z[1] * l1 + Z[2] * l2
        mm = dalam & (z > zbuf[ya:yb, xa:xb])
        if not mm.any():
            return
        Nn = (l0[mm][:, None] * ad.N[i, 0] + l1[mm][:, None] * ad.N[i, 1] + l2[mm][:, None] * ad.N[i, 2])
        Nn /= np.linalg.norm(Nn, axis=1, keepdims=True) + 1e-9
        c = self._warnai(Nn, np.repeat(ad.C[i][None], len(Nn), 0), np.full(len(Nn), ad.K[i]), kanan, atas, ke_kamera)
        a = ad.A[i]
        # tepi kaca lebih pekat (fresnel sederhana)
        fres = 1 - np.abs(Nn @ ke_kamera)
        a_px = np.clip(a + 0.5 * fres ** 2, 0, 0.95)[:, None]
        sub = kanvas[ya:yb, xa:xb]
        sub[mm] = sub[mm] * (1 - a_px) + c * a_px
        sa = alfa[ya:yb, xa:xb]
        sa[mm] = np.maximum(sa[mm], a_px[:, 0])

    def _warnai(self, Nn, C, K, kanan, atas, ke_kamera):
        L1 = -0.70 * kanan + 0.60 * atas + 0.40 * ke_kamera; L1 /= np.linalg.norm(L1)
        L2 = 0.80 * kanan - 0.05 * atas + 0.55 * ke_kamera; L2 /= np.linalg.norm(L2)
        d1 = np.clip(Nn @ L1, 0, 1); d2 = np.clip(Nn @ L2, 0, 1)
        hv = L1 + ke_kamera; hv /= np.linalg.norm(hv)
        spek = np.clip(Nn @ hv, 0, 1) ** 28 * (0.08 + 0.55 * K)
        tepi = (1 - np.clip(Nn @ ke_kamera, 0, 1)) ** 3 * 0.10
        terang = 0.30 + 0.78 * d1 + 0.14 * d2
        c = C * terang[:, None] + (spek + tepi)[:, None]
        return np.clip(c, 0, 1).astype(np.float32)

    def _garis(self, kanvas, alfa, tid, nbuf, zbuf, t):
        ad = self.ad
        sid = np.where(tid >= 0, ad.S[np.clip(tid, 0, None)], -1)
        tepi = np.zeros(tid.shape, dtype=bool)
        cos_ambang = math.cos(math.radians(38))
        dz_ambang = 1.5 * self.skala / max(self.ss, 1)
        for dy, dx in ((0, 1), (1, 0)):
            a_sid = sid[: sid.shape[0] - dy, : sid.shape[1] - dx]
            b_sid = sid[dy:, dx:]
            a_n = nbuf[: nbuf.shape[0] - dy, : nbuf.shape[1] - dx]
            b_n = nbuf[dy:, dx:]
            a_z = zbuf[: zbuf.shape[0] - dy, : zbuf.shape[1] - dx]
            b_z = zbuf[dy:, dx:]
            beda = (a_sid != b_sid)
            sama = (a_sid == b_sid) & (a_sid >= 0)
            lipat = sama & ((a_n * b_n).sum(-1) < cos_ambang)
            with np.errstate(invalid="ignore"):
                loncat = sama & (np.abs(a_z - b_z) > dz_ambang)
            e = beda | lipat | loncat
            # garis milik piksel yang lebih dekat ke kamera
            a_dekat = a_z >= b_z
            tepi[: tepi.shape[0] - dy, : tepi.shape[1] - dx] |= e & a_dekat & (a_sid >= 0)
            tepi[dy:, dx:] |= e & ~a_dekat & (b_sid >= 0)
            tepi[: tepi.shape[0] - dy, : tepi.shape[1] - dx] |= e & (b_sid < 0) & (a_sid >= 0)
            tepi[dy:, dx:] |= e & (a_sid < 0) & (b_sid >= 0)
        tebal = float(self.ad.d["gaya"]["tebal_garis"]) * self.ss * self.skala_keluar
        r = max(int(round(tebal / 2 - 0.5)), 0)
        if r > 0:
            im = Image.fromarray((tepi * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))
            tepi = np.asarray(im) > 0
        aktif = ad.langkah_aktif(t)
        warna_garis = np.broadcast_to(self.garis, kanvas.shape).copy()
        if aktif is not None:
            bagian_aktif = [i for i, b in enumerate(ad.bagian) if b["langkah"] == aktif]
            bid = np.where(tid >= 0, ad.B[np.clip(tid, 0, None)], -1)
            sorot = np.isin(bid, bagian_aktif)
            if r > 0:
                sorot = np.asarray(Image.fromarray((sorot * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))) > 0
            warna_garis[sorot] = self.aksen
        kanvas[tepi] = kanvas[tepi] * 0.12 + warna_garis[tepi] * 0.88
        alfa[tepi] = 1

    def _bayangan(self, kanvas, P, legap, kanan, atas, ke_kamera, dorong):
        # lantai ikut bagian terendah tiap bingkai: bagian yang lepas ke bawah tidak meninggalkan bayangan melayang
        z = self.ad.lantai
        if legap.any():
            z = min(z, float(P[legap][..., 2].min()))
        lantai = P.copy(); lantai[..., 2] = z
        X, Y, _ = self.proyeksi(lantai[legap], kanan, atas, ke_kamera, dorong)
        f = 4
        im = Image.new("L", (self.W2 // f + 1, self.H2 // f + 1), 0)
        dr = ImageDraw.Draw(im)
        for i in range(len(X)):
            dr.polygon([(X[i, k] / f, Y[i, k] / f) for k in range(3)], fill=255)
        im = im.filter(ImageFilter.GaussianBlur(10 * self.skala_keluar * self.ss / 2 + 2))
        im = im.resize((self.W2, self.H2), Image.BILINEAR)
        s = np.asarray(im, dtype=np.float32)[..., None] / 255.0
        kanvas *= (1 - 0.20 * s)

    def _label(self, img, f, t, kanan, atas, ke_kamera, dorong, catat, kotak_benda, tutupan):
        ad = self.ad
        if t >= ad.mulai_menyatu + ad.d["waktu"]["menyatu"] * 0.3:
            return
        sk = self.skala_keluar * self.ss
        dr = ImageDraw.Draw(img)
        k = ad.d["kanvas"]
        atas_area, bawah_area = k["area"][0] * sk, k["area"][1] * sk
        pinggir = 64 * sk
        kiri_list, kanan_list = [], []
        for i, b in enumerate(ad.bagian):
            if not b["label"]:
                continue
            if b["langkah"] == 0:
                t0 = ad.mulai_tahan  # bagian diam diberi label saat semua sudah terlepas
            else:
                t0 = ad.mulai[b["langkah"]] + ad.d["waktu"]["gerak"] * 0.55
            if t < t0:
                continue
            muncul = min((t - t0) / 0.25, 1.0)
            if t >= ad.mulai_menyatu:
                muncul *= max(0.0, 1 - (t - ad.mulai_menyatu) / (ad.d["waktu"]["menyatu"] * 0.3))
            pos = b["pusat"] + f[i] * b["lepas"]
            x, y, _ = self.proyeksi(pos[None], kanan, atas, ke_kamera, dorong)
            x, y = float(x[0]), float(y[0])
            item = {"x": x, "y": y, "teks": b["label"], "a": muncul, "id": b["id"]}
            if b["id"] in self._sisi:  # sisi label dipilih sekali, lalu tetap (tidak lompat)
                item["tetap"] = True
                (kiri_list if self._sisi[b["id"]] == "kiri" else kanan_list).append(item)
                continue
            tengah_benda = (kotak_benda[0] + kotak_benda[1]) / 2
            (kiri_list if x < tengah_benda else kanan_list).append(item)
        # pindah sisi bila teks tidak muat di luar benda
        celah = 36 * sk
        def tepi_pita(y, x_cad):
            y0b = int(max(y - self.font.size * 0.9, 0)); y1b = int(min(y + self.font.size * 0.9, tutupan.shape[0]))
            kol = np.nonzero(tutupan[y0b:y1b].max(axis=0) > 0.05)[0] if y1b > y0b else np.array([])
            return (float(kol.min()), float(kol.max())) if len(kol) else (x_cad, x_cad)

        def muat(it, sisi):
            lebar = dr.textlength(it["teks"], font=self.font)
            kb, nb = tepi_pita(it["y"], it["x"])
            if sisi == "kiri":
                return min(kb, it["x"]) - celah - lebar >= pinggir
            return max(nb, it["x"]) + celah + lebar <= self.W2 - pinggir
        for it in list(kiri_list):
            if not it.get("tetap") and not muat(it, "kiri") and muat(it, "kanan"):
                kiri_list.remove(it); kanan_list.append(it)
        for it in list(kanan_list):
            if not it.get("tetap") and not muat(it, "kanan") and muat(it, "kiri"):
                kanan_list.remove(it); kiri_list.append(it)
        for sisi, daftar in (("kiri", kiri_list), ("kanan", kanan_list)):
            for it in daftar:
                self._sisi.setdefault(it["id"], sisi)
        for sisi, daftar in (("kiri", kiri_list), ("kanan", kanan_list)):
            daftar.sort(key=lambda it: it["y"])
            jarak = self.font.size * 1.7
            posisi = []
            for it in daftar:
                y = min(max(it["y"], atas_area + self.font.size), bawah_area - self.font.size)
                if posisi and y < posisi[-1] + jarak:
                    y = posisi[-1] + jarak
                posisi.append(y)
            # dorong balik ke atas bila ada yang lewat batas bawah
            for j in range(len(posisi) - 1, -1, -1):
                batas = bawah_area - self.font.size if j == len(posisi) - 1 else posisi[j + 1] - jarak
                posisi[j] = min(posisi[j], batas)
            for it, ly in zip(daftar, posisi):
                lebar_teks = dr.textlength(it["teks"], font=self.font)
                # tepi benda di pita baris label ini (bukan seluruh benda)
                kiri_b, kanan_b = tepi_pita(ly, it["x"])
                if sisi == "kiri":
                    batas = min(kiri_b, it["x"]) - celah
                    tx = max(pinggir, batas - lebar_teks); ujung = tx + lebar_teks + 14 * sk
                else:
                    batas = max(kanan_b, it["x"]) + celah
                    tx = min(self.W2 - pinggir - lebar_teks, batas); ujung = tx - 14 * sk
                if catat is not None and ((sisi == "kiri" and tx + lebar_teks > kiri_b) or (sisi == "kanan" and tx < kanan_b)):
                    catat.setdefault("label_tabrak", set()).add(it["id"])
                a = it["a"]
                gc = tuple(int(c * 255) for c in self.garis) + (int(255 * a),)
                ac = tuple(int(c * 255) for c in self.aksen) + (int(255 * a),)
                lapis = Image.new("RGBA", img.size, (0, 0, 0, 0))
                ld = ImageDraw.Draw(lapis)
                tekuk_x = it["x"] + (-1 if sisi == "kiri" else 1) * 40 * sk
                tekuk_x = min(tekuk_x, ujung) if sisi == "kiri" else max(tekuk_x, ujung)
                ld.line([(it["x"], it["y"]), (tekuk_x, ly), (ujung, ly)], fill=gc, width=max(int(2.5 * sk), 1))
                rr = 7 * sk
                ld.ellipse([it["x"] - rr, it["y"] - rr, it["x"] + rr, it["y"] + rr], fill=ac)
                ld.text((tx, ly), it["teks"], font=self.font, fill=gc, anchor="lm")
                if img.mode == "RGBA":
                    img.alpha_composite(lapis)
                else:
                    img.paste(lapis, (0, 0), lapis)
                if catat is not None:
                    bb = ld.textbbox((tx, ly), it["teks"], font=self.font, anchor="lm")
                    catat.setdefault("label", []).append({"t": round(t, 2), "id": it["id"], "kotak": [v / sk for v in bb]})


# ----------------------------------------------------------------- pemeriksa
def periksa(ad, pr):
    """Cek yang bisa dihitung. Mengembalikan daftar (tingkat, pesan)."""
    hasil = []
    pr._kamera_pada(ad.mulai_tahan)
    kanan, atas, ke_kamera, dorong = pr.basis(ad.mulai_tahan)
    for i, b in enumerate(ad.bagian):
        p0 = b["pusat"]; p1 = b["pusat"] + b["lepas"]
        x0, y0, _ = pr.proyeksi(p0[None], kanan, atas, ke_kamera, dorong)
        x1, y1, _ = pr.proyeksi(p1[None], kanan, atas, ke_kamera, dorong)
        geser_px = math.hypot(x1[0] - x0[0], y1[0] - y0[0]) / (pr.ss * pr.skala_keluar)
        if np.linalg.norm(b["lepas"]) > 0 and geser_px < 60:
            hasil.append(("PERINGATAN", f"bagian '{b['id']}' cuma bergeser {geser_px:.0f} px saat terlepas (kurang terlihat, perbesar 'lepas')"))
    # tabrakan saat terlepas penuh (kotak pembatas tiap bagian)
    kotak = []
    for i, b in enumerate(ad.bagian):
        Vb = ad.V[ad.B == i].reshape(-1, 3) + b["lepas"]
        kotak.append((Vb.min(0), Vb.max(0)))
    for i in range(len(kotak)):
        for j in range(i + 1, len(kotak)):
            a0, a1 = kotak[i]; b0, b1 = kotak[j]
            irisan = np.clip(np.minimum(a1, b1) - np.maximum(a0, b0), 0, None)
            vol = irisan.prod()
            kecil = min((a1 - a0).prod(), (b1 - b0).prod()) + 1e-9
            if vol / kecil > 0.35:
                hasil.append(("PERINGATAN", f"saat terlepas, '{ad.bagian[i]['id']}' dan '{ad.bagian[j]['id']}' masih bertumpuk {vol / kecil:.0%}"))
    if len(ad.urut_langkah) < 3:
        hasil.append(("PERINGATAN", "kurang dari 3 langkah: bongkar terasa datar"))
    if len(ad.bagian) > 9:
        hasil.append(("PERINGATAN", f"{len(ad.bagian)} bagian: terlalu ramai, pilih 4-6 yang penting"))
    for b in ad.bagian:
        if len(b["label"]) > 18:
            hasil.append(("PERINGATAN", f"label '{b['label']}' kepanjangan (>18 huruf), sulit dibaca di HP"))
    if ad.durasi > 20:
        hasil.append(("INFO", f"durasi {ad.durasi:.1f} dtk (panjang untuk pamer; wajar bila mengikuti narasi)"))
    return hasil


# ----------------------------------------------------------------- utama
def main():
    ap = argparse.ArgumentParser(description="Render animasi bedah benda 3D isometrik")
    ap.add_argument("adegan")
    ap.add_argument("--keluar", help="berkas MP4 keluaran (bawaan: hasil/<nama-adegan>.mp4)")
    ap.add_argument("--pratinjau", action="store_true", help="setengah ukuran, lebih cepat")
    ap.add_argument("--lembar", action="store_true", help="lembar kontak 12 bingkai saja")
    ap.add_argument("--diam", type=float, help="satu gambar di detik ini")
    ap.add_argument("--transparan", action="store_true", help="urutan PNG berlatar transparan")
    a = ap.parse_args()
    with open(a.adegan, encoding="utf-8") as fh:
        data = json.load(fh)
    # gaya milik pengguna: gaya.json di folder adegan atau folder induknya
    folder_cari = os.path.dirname(os.path.abspath(a.adegan))
    for _ in range(4):
        jalur_gaya = os.path.join(folder_cari, "gaya.json")
        if os.path.exists(jalur_gaya):
            with open(jalur_gaya, encoding="utf-8") as fh:
                gaya_pengguna = json.load(fh)
            kosong = [k for k, v in gaya_pengguna.items() if "ISI" in json.dumps(v)]
            if kosong and not data.get("gaya"):
                sys.exit(f"gaya.json belum diisi ({', '.join(kosong)}). Isi dulu warna latar, aksen, dan huruf milikmu.")
            if not kosong:
                data["gaya"] = gabung({k: v for k, v in gaya_pengguna.items()}, data.get("gaya") or {})
            break
        folder_cari = os.path.dirname(folder_cari)
    try:
        ad = Adegan(data)
    except ValueError as e:
        sys.exit(f"Adegan bermasalah: {e}")
    pr = Perender(ad, pratinjau=a.pratinjau or a.lembar, transparan=a.transparan)
    nama = os.path.splitext(os.path.basename(a.adegan))[0]
    folder = os.path.join(os.path.dirname(os.path.abspath(a.adegan)), "hasil")
    os.makedirs(folder, exist_ok=True)
    print(f"Adegan '{ad.judul}': {len(ad.bagian)} bagian, {len(ad.urut_langkah)} langkah, {len(ad.V)} segitiga, durasi {ad.durasi:.1f} dtk")
    for tingkat, pesan in periksa(ad, pr):
        print(f"[{tingkat}] {pesan}")
    if a.diam is not None:
        out = os.path.join(folder, f"{nama}-diam-{a.diam:.1f}.png")
        pr.bingkai(a.diam).save(out)
        print("Gambar:", out)
        return
    if a.lembar:
        waktu = np.linspace(0, ad.durasi - 1e-3, 12)
        ims = [pr.bingkai(float(t)).convert("RGB") for t in waktu]
        w, h = ims[0].size
        sk = 0.5
        tw, th = int(w * sk), int(h * sk)
        lembar = Image.new("RGB", (tw * 4, th * 3), (255, 255, 255))
        d = ImageDraw.Draw(lembar)
        for i, (im, t) in enumerate(zip(ims, waktu)):
            x, y = (i % 4) * tw, (i // 4) * th
            lembar.paste(im.resize((tw, th)), (x, y))
            d.text((x + 8, y + 8), f"{t:.1f}s", fill=(200, 0, 0))
        out = os.path.join(folder, f"{nama}-lembar.png")
        lembar.save(out)
        print("Lembar kontak:", out)
        return
    if not shutil.which("ffmpeg") and not a.transparan:
        sys.exit("ffmpeg tidak ditemukan. Pasang ffmpeg dulu (lihat BACA-DULU.md).")
    fps = int(ad.d["kanvas"]["fps"])
    n = int(round(ad.durasi * fps))
    catat = {}
    if a.transparan:
        out_dir = os.path.join(folder, f"{nama}-png")
        os.makedirs(out_dir, exist_ok=True)
        for i in range(n):
            pr.bingkai(i / fps, catat).save(os.path.join(out_dir, f"{i:05d}.png"))
            if i % fps == 0:
                print(f"  {i}/{n}", flush=True)
        print("PNG transparan:", out_dir)
        return
    out = a.keluar or os.path.join(folder, f"{nama}{'-pratinjau' if a.pratinjau else ''}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{pr.Wo}x{pr.Ho}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
           "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    terang_lalu = None; loncat_maks = 0.0
    for i in range(n):
        im = pr.bingkai(i / fps, catat).convert("RGB")
        arr = np.asarray(im)
        terang = float(arr.mean())
        if terang_lalu is not None:
            loncat_maks = max(loncat_maks, abs(terang - terang_lalu))
        terang_lalu = terang
        proc.stdin.write(arr.tobytes())
        if i % fps == 0:
            print(f"  bingkai {i}/{n}", flush=True)
    proc.stdin.close(); proc.wait()
    if proc.returncode != 0:
        sys.exit("ffmpeg gagal menulis video")
    # label di luar bingkai / bertabrakan
    masalah_label = set()
    kotak_per_t = {}
    for lb in catat.get("label", []):
        x0, y0, x1, y1 = lb["kotak"]
        if x0 < 0 or y0 < 0 or x1 > ad.d["kanvas"]["lebar"] or y1 > ad.d["kanvas"]["tinggi"]:
            masalah_label.add(f"label '{lb['id']}' keluar bingkai")
        kotak_per_t.setdefault(lb["t"], []).append((lb["id"], (x0, y0, x1, y1)))
    for t, daftar in kotak_per_t.items():
        for i in range(len(daftar)):
            for j in range(i + 1, len(daftar)):
                a0, b0 = daftar[i][1], daftar[j][1]
                if a0[0] < b0[2] and b0[0] < a0[2] and a0[1] < b0[3] and b0[1] < a0[3]:
                    masalah_label.add(f"label '{daftar[i][0]}' menimpa '{daftar[j][0]}'")
    for idl in sorted(catat.get("label_tabrak", [])):
        masalah_label.add(f"label '{idl}' menimpa benda (kurang ruang: pendekkan label atau perkecil benda)")
    for m in sorted(masalah_label):
        print("[PERINGATAN]", m)
    if loncat_maks > 20:
        print(f"[PERINGATAN] kecerahan meloncat {loncat_maks:.0f}/255 antarbingkai (kedip?)")
    print("Video:", out, f"({n} bingkai, {fps} fps)")


if __name__ == "__main__":
    main()
