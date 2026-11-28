---
name: bedah-produk-3d
description: Bikin animasi 3D isometrik "bedah benda" untuk video, yaitu produk utuh yang terbelah jadi bagian-bagian berlabel satu per satu, ditahan, lalu menyatu lagi. Hasilnya MP4 9:16. Pakai saat pengguna minta bongkar, bedah, atau isi produk dalam 3D, exploded view, atau animasi "isinya ada apa aja".
---

# Bedah produk 3D

## 1. Hasil
Video MP4 9:16 (1080×1920, 30 fps), biasanya 8–12 detik:
- benda tampil utuh;
- bagian-bagiannya terlepas satu per satu, tiap bagian diberi label bergaris tipis;
- semua bagian ditahan sebentar sementara kamera bergeser pelan;
- benda menyatu lagi.

Bisa juga urutan PNG berlatar transparan untuk ditempel di atas video lain.

## 2. Bahan dari pengguna
- **Wajib:** nama benda (mis. "charger HP 20W", "botol serum pump").
- **Opsional:**
  - foto benda, untuk proporsi dan warna;
  - kalimat narasi yang mengiringi, supaya tiap langkah ikut kalimatnya (lihat §6).

## 3. Prasyarat dan aman
1. Cek dulu `python3 --version` (≥3.9), `python3 -c "import numpy, PIL"`, dan `ffmpeg -version`.
2. Kalau ada yang belum terpasang, **jelaskan apa yang akan dipasang dan minta izin dulu**. Biasanya `pip install numpy pillow`; ffmpeg lewat pengelola paket sistem.
3. Kerja hanya di folder proyek ini. Jangan menyentuh berkas lain di komputer pengguna.

## 4. Gaya milikmu (wajib diisi pengguna)
Skrip otomatis membaca `gaya.json` di folder utama, yang berisi dua warna latar, satu warna aksen, dan satu huruf. Isian `gaya` di `adegan.json` boleh menimpanya.
- Kalau masih berisi `ISI`, **tanya pengguna dulu** dalam satu pertanyaan: warna latar terang (2 warna untuk gradasi), warna aksen, dan berkas huruf (boleh dikosongkan untuk huruf bawaan).
- Jangan mengarang gaya sendiri. Setiap pengguna punya gayanya sendiri, jadi hasilnya tidak seragam.

## 5. CARA
1. **Kenali bendanya.** Tulis ukuran nyata dalam mm dan susunan isi yang umum untuk jenis benda itu.
   - Pakai pengetahuan umum yang benar. Kalau ragu, sederhanakan.
   - Jangan mengarang angka spesifikasi, dan jangan menulis merek atau logo.
2. **Pilih 4–6 bagian** yang paling penting untuk pesan (lihat KAPAN). Bagian kecil yang tidak penting digabung ke bagian terdekat.
3. **Tulis `adegan.json`** di folder proyek (format lengkap: `REFERENSI-ADEGAN.md`).
   - Bentuk dasar: `kotak` (bisa bersudut bulat), `silinder`, `putaran` (profil diputar, cocok untuk botol, gelas, tutup), `bola`, dan `prisma`.
   - Satu bagian boleh terdiri dari beberapa bentuk.
   - Bagian dalam benar-benar diletakkan **di dalam** cangkang, di posisi aslinya.
   - Arah `lepas`: sebagian besar searah (biasanya naik, sumbu z), bertingkat dari luar ke dalam. Bagian yang di dunia nyata keluar ke samping (baterai, laci) boleh lepas ke samping.
   - Jarak `lepas` minimal setinggi bagian itu sendiri, supaya terpisah jelas.
   - Bagian yang diam (badan utama) diberi `lepas` [0,0,0].
4. **Cek cepat:** `python3 .claude/skills/bedah-produk-3d/skrip/bedah3d.py adegan.json --lembar`. Lalu **buka dan lihat gambar** `hasil/adegan-lembar.png`, perbaiki, dan ulangi sampai lolos §9.
5. **Render:** `python3 .claude/skills/bedah-produk-3d/skrip/bedah3d.py adegan.json` → `hasil/adegan.mp4`. Pada laptop biasa, render ±1–3 menit untuk 10 detik video.
6. Lapor ke pengguna: path video, daftar bagian, dan hal yang sengaja disederhanakan.

## 6. Baca momen (kalau ada narasi)
Kalau pengguna memberi kalimat narasi:
- Pecah narasi per klausa.
- Satu klausa = satu langkah lepas, dengan urutan bagian mengikuti urutan yang disebut narasi.
- Isi `langkah_detik` dengan lama tiap klausa dalam detik.

Tanpa narasi (pamer kilat), biarkan tempo bawaan skrip, ±1 detik per langkah.

## 7. KAPAN (aturan rasa)
1. Pakai bedah 3D hanya untuk **benda fisik yang isinya atau cara kerjanya memang bagian dari pesan** dan sulit difilmkan (membongkar sungguhan mahal, berbahaya, atau tidak mungkin). Bukan untuk hiasan.
2. **Sedikit tapi penting.** Dari puluhan komponen asli, tampilkan hanya bagian yang menjelaskan pesan (4–6). Sisanya digabung.
3. **Satu kalimat, satu langkah.** Saat menjelaskan, tiap aksi bongkar mengikuti satu klausa narasi, kira-kira 4–5 detik per aksi.
4. **Selalu kembali ke benda utuh di akhir**, supaya penonton ingat bendanya.
5. Di dalam video, taruh di **momen narasi yang membahas isi atau cara kerja** ("di dalamnya ada…"), yaitu momen ketika 3D membuat penjelasan lebih jelas atau lebih menarik.
6. Cukup figur isometrik yang rapi dan jelas. Jangan mengejar 3D fotoreal atau dunia 3D penuh; yang dicari adalah kejelasan.

## 8. Dilarang (kebiasaan bawaan AI)
- Semua bagian meledak bersamaan.
- Lebih dari 8 bagian.
- Label panjang (lebih dari 18 huruf).
- Teks, merek, atau logo di permukaan benda.
- Angka spesifikasi karangan.
- Kamera berputar cepat atau terus-menerus.
- Warna acak berbeda di tiap bagian. Pakai warna yang masuk akal untuk benda itu, plus warna aksen dari `gaya.json`.

## 9. Periksa sendiri sebelum lapor
- Skrip tidak mencetak `[PERINGATAN]`. Kalau ada, perbaiki dulu.
- Di lembar kontak:
  1. tiap bagian terpisah jelas saat terlepas;
  2. label tidak menimpa benda atau label lain;
  3. benda cukup besar dan berada di tengah atas (ruang bawah untuk teks video);
  4. urutan lepas masuk akal (luar ke dalam);
  5. bingkai terakhir = benda utuh lagi.
- Hitungan: 4–6 bagian bergerak, minimal 3 langkah, semua label maksimal 18 huruf.

## 10. Kalau gagal
| Gejala | Lakukan |
|---|---|
| `ffmpeg tidak ditemukan` | minta izin, pasang ffmpeg, lalu ulangi |
| `pip` menolak (externally managed) | buat lingkungan: `python3 -m venv .venv && .venv/bin/pip install numpy pillow`, lalu jalankan skrip dengan `.venv/bin/python` |
| `Pillow terlalu lama` | `pip install -U pillow` |
| render terlalu lama | pakai `--pratinjau` saat mencoba-coba; render penuh sekali di akhir |
| bagian tembus/hilang | cek `pusat` dan `ukuran`; bagian dalam harus di dalam cangkang, bukan memotong dinding |
| label menimpa | pendekkan label, kurangi bagian, atau ubah `kamera.isi` jadi lebih kecil |

## 11. Batas
Ini **ilustrasi**, bukan gambar teknik atau bukti. Bentuknya disederhanakan dari bentuk dasar, jadi jangan dipakai untuk klaim ukuran atau keamanan produk.

## 12. Diuji di
| Alat | Model | OS | Tanggal | Hasil |
|---|---|---|---|---|
| Claude Code di aplikasi Claude desktop (Claude Code 2.1.330) | Opus 5.5, effort Extra | macOS 27.0.1, Python 3.9.6, numpy 2.0.2, Pillow 11.3.0, ffmpeg 7.1 | 28 Nov 2026 | charger HP: video 9,3 dtk, ±22 menit (termasuk merapikan label) |
| Claude Code terminal (2.1.332) | Opus 5.5, effort bawaan | idem | 28 Nov 2026 | charger, tumbler stainless, botol serum airless: 3 dari 3 jadi, 4–8 menit per video |

Belum diuji: paket Pro secara langsung (diuji di paket tim), Windows, Antigravity, OpenCode.
