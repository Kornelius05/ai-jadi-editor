# Jurus #1 · Bedah produk 3D

Isi folder ini bisa dipakai agen AI untuk membuat animasi 3D "bedah benda" dari **nama produkmu**: produk tampil utuh, bagian-bagiannya terlepas satu per satu dengan label, lalu menyatu lagi. Hasilnya video 9:16 yang siap ditempel ke konten.

## Cara pakai (3 langkah)
1. **Isi gaya milikmu** di `gaya.json`: dua warna latar, satu warna aksen, dan berkas huruf (boleh `null` untuk huruf bawaan). Isi ini wajib supaya hasilmu tidak sama dengan orang lain.
2. **Buka folder ini** di alat AI-mu (lihat "Alat yang bisa dipakai" di bawah).
3. **Ketik satu kalimat**, misalnya:

   > Bikinin animasi bedah 3D charger HP, ikutin skill di folder ini.

Video jadi di folder `hasil/`.

## Contoh kalimat per bidang
- Gadget: "Bikinin animasi bedah 3D charger HP, ikutin skill di folder ini."
- Perabot rumah: "Bikinin animasi bedah 3D tumbler stainless, ikutin skill di folder ini."
- Kecantikan: "Bikinin animasi bedah 3D botol serum airless pump, ikutin skill di folder ini."

Ganti nama bendanya dengan produk yang kamu bahas. Paling cocok untuk benda yang **isinya** jadi bahan obrolan (kenapa bisa dingin lama, kenapa pompanya nggak pakai sedotan, isinya ada apa aja).

Mau langkahnya ikut narasimu? Tambahkan kalimat narasinya di prompt, misalnya: *"…ikutin narasi ini: 'Di dalamnya ada trafo, lalu kapasitor, lalu …'"*.

## Alat yang bisa dipakai
| Alat | Cara buka | Catatan |
|---|---|---|
| Claude Code (app atau terminal) | buka folder ini sebagai folder proyek | skill terbaca dari `.claude/skills/` |
| Antigravity | buka folder ini | baca `AGENTS.md` |
| OpenCode / alat lain | buka folder ini | baca `AGENTS.md`; skill ada di `.agents/skills/` |

Folder yang namanya diawali titik (`.claude`, `.agents`) tersembunyi di Finder/Explorer. Itu normal, jangan dihapus.

## Yang dibutuhkan di laptop
- Python 3.9 ke atas, dengan paket `numpy` dan `pillow`.
- ffmpeg.

Belum punya? Agen akan mengecek dan **minta izin dulu** sebelum memasang. Kalau mau pasang sendiri: `pip install numpy pillow`, lalu ffmpeg dari situs resminya atau lewat pengelola paket di laptopmu.

## Kalau error
Salin pesan error-nya ke agen, lalu ketik:

> perbaiki error ini di laptop saya, jelaskan dulu apa yang mau kamu ubah

## Batas jujur
- Ini **ilustrasi**, bukan gambar teknik. Bentuknya disederhanakan dari bentuk dasar (kotak, silinder, botol putar).
- Jangan dipakai untuk klaim ukuran, keamanan, atau kandungan produk.
- Tanpa merek dan logo di benda.

## Diuji di
| Alat | Model | OS | Tanggal | Hasil |
|---|---|---|---|---|
| Claude Code di aplikasi Claude desktop (Claude Code 2.1.330) | Opus 5.5, effort Extra | macOS 27.0.1, Python 3.9.6, numpy 2.0.2, Pillow 11.3.0, ffmpeg 7.1 | 28 Nov 2026 | charger HP: video 9,3 dtk, ±22 menit (termasuk merapikan label) |
| Claude Code terminal (2.1.332) | Opus 5.5, effort bawaan | idem | 28 Nov 2026 | charger, tumbler stainless, botol serum airless: 3 dari 3 jadi, 4–8 menit per video |

Belum diuji: paket Pro secara langsung (diuji di paket tim), Windows, Antigravity, OpenCode.
