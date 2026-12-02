---
name: stabilo-kalimat
description: Bikin efek kliping artikel dengan stabilo. Screenshot paragraf artikel/berita muncul, kamera mendorong pelan, lalu garis stabilo kuning tergambar menyapu kalimat kuncinya baris demi baris, dengan bunyi spidol. Agen bisa memilih sendiri kalimat paling penting. Hasilnya MP4 9:16. Pakai saat pengguna minta stabilo/highlight kalimat di screenshot artikel, kliping berita, "tandain kalimat penting", atau efek bukti tertulis.
---

# Stabilo kalimat kunci di screenshot artikel

## 1. Hasil
Satu video MP4 9:16 (1080×1920, 30 fps) per screenshot, ±2,5–3,5 detik:
- kartu kliping (screenshot asli, sudut membulat, bayangan halus) muncul di tengah layar;
- kamera mendorong pelan ke arah kalimat yang dipilih;
- garis stabilo kuning tergambar kiri→kanan menyapu kalimat itu, baris demi baris, dengan bunyi gesekan spidol;
- sesudah selesai, teks lain sedikit memudar supaya kalimatnya menonjol.

Latar: warna gelap dari `gaya.json`, atau video/foto pertama yang ada di folder `latar/` (mis. potongan video talking head-mu, jadi kliping langsung menempel di atas video).

Keluaran di `hasil/`:
- `stabilo-<nama>.mp4`: video per screenshot.
- `stabilo-semua.mp4`: semua klip berurutan (kalau lebih dari satu).
- `log/teks/<nama>.txt`: teks hasil OCR dengan kalimat bernomor.
- `log/lembar-deteksi.png`: semua screenshot dengan kotak di kalimat yang distabilo.
- `log/cek-<nama>.png`: bingkai akhir, kotak hijau = baris teks, kotak merah = area stabilo.
- `log/laporan.json`: kalimat yang dipakai, ukur ulang, dan waktu kerja.

### Varian gaya (versi pro)
Selain gaya dasar (`datar`), skill ini punya 4 varian gerak yang terasa lebih "dokumenter":
| Varian | Tampilan |
|---|---|
| `miring-kiri` / `miring-kanan` | kertas dilihat dari samping (perspektif 3D), kamera menyusuri kalimat mengikuti ujung stabilo, bagian kertas yang jauh dari kalimat melembut seperti fokus lensa |
| `lampu` | ruangan gelap, sorot lampu hangat masuk dari samping lalu berjalan mengikuti stabilo dan berhenti di kalimatnya |
| `angkat` | sesudah distabilo, kalimatnya terangkat dari kertas dengan bayangan, kertas di belakangnya meredup |

Pilih lewat `gaya.json` (`"varian": "lampu"`) atau `--varian` di perintah `buat`. `--varian semua` merender semua varian per screenshot dan membuat `hasil/varian-<nama>.mp4` (semua varian dalam satu layar, buat membandingkan).

## 2. Bahan dari pengguna
- **Wajib:** screenshot paragraf di folder `screenshot/` (1–10 berkas). Urutan nama berkas = urutan di `stabilo-semua.mp4`.
- **Opsional:** kalimat yang mau distabilo per screenshot. Kalau pengguna tidak menyebut, **kamu yang memilih** (lihat §7), tanpa bertanya.
- **Opsional:** satu video atau foto di `latar/`.

## 3. Prasyarat dan aman
1. Jalankan `python3 .claude/skills/stabilo-kalimat/skrip/stabilo.py cek`.
2. Kalau ada yang belum terpasang, **jelaskan apa yang akan dipasang dan minta izin dulu**. Biasanya `pip install numpy pillow`; ffmpeg lewat pengelola paket sistem.
3. Skill ini memakai OCR bawaan macOS, jadi **hanya jalan di Mac**. Di Windows/Linux, bilang terus terang ke pengguna, jangan mengakali.
4. Kerja hanya di folder proyek ini. Jangan menyentuh berkas lain di komputer pengguna.

## 4. Gaya
Skrip membaca `gaya.json` di folder utama (warna latar, warna stabilo, detik mulai, seberapa pudar teks lain, dll.). Isinya sudah siap pakai.
- **Jangan bertanya soal gaya** kalau pengguna tidak menyinggungnya. Pakai apa adanya, lalu di laporan sebut bahwa warna dan detik mulai bisa diubah di `gaya.json`.
- Kalau pengguna menyebut warna atau detik tertentu, ubah `gaya.json` sesuai permintaannya.

## 5. CARA
1. **Baca teksnya:**
   `python3 .claude/skills/stabilo-kalimat/skrip/stabilo.py baca`
   Keluarannya daftar kalimat bernomor per screenshot. Panggilan pertama bisa ±1 menit (memuat OCR).
2. **Tentukan kalimat per screenshot.**
   - Pengguna menyebut kalimatnya → pakai itu.
   - Pengguna minta "kalimat paling penting" atau tidak menyebut → pilih sendiri dengan aturan §7.
   - Tulis pilihannya ke `hasil/pilihan.json`. Isinya nomor kalimat dari langkah 1, atau teks kalimat persis:
     `{"01-wa.png": [3], "02-gmail.png": [2, 3], "03-ai.png": "teks kalimat persis"}`
     `[2, 3]` = dua kalimat berurutan sekaligus (jarang perlu).
3. **Buat:**
   `python3 .claude/skills/stabilo-kalimat/skrip/stabilo.py buat`
   Kalau pengguna minta varian tertentu ("versi lampu", "miring dari kanan", "semua variasi"), tambahkan `--varian <nama>` atau `--varian semua`.
   Satu perintah ini merender semua klip, menggabungkannya, lalu mengukur ulang hasilnya. Di laptop biasa ±5–10 detik per screenshot.
4. **Lihat sendiri** `hasil/log/lembar-deteksi.png`, lalu `hasil/log/cek-<nama>.png`. Kotak merah harus menutup kalimat pilihanmu, tidak lebih, tidak kurang.
5. Screenshot yang ditolak skrip (buram, huruf terlalu kecil, teks tidak terbaca) **tidak usah diperbaiki sendiri**. Cukup sebut di laporan beserta alasannya.
6. **Lapor** ke pengguna dalam beberapa baris:
   - path video;
   - per screenshot: kalimat yang distabilo (kutip persis) + satu kalimat alasan kalau kamu yang memilih;
   - yang ditolak dan alasannya;
   - hasil ukur (cakupan stabilo, OCR ulang) dan lama kerja dari `laporan.json`.

Jangan merender ulang tanpa alasan, dan jangan mengubah skrip kecuali ada error.

## 6. Waktu dan narasi
- `mulai_stabilo_dtk` = detik stabilo mulai menyapu. Samakan dengan detik kalimat itu mulai diucapkan di narasi.
- Kecepatan sapuan otomatis mengikuti panjang baris. Kartu ditahan `tahan_dtk` sesudah selesai supaya sempat dibaca.

## 7. KAPAN (aturan rasa)
Memilih kalimat:
1. Pilih kalimat yang memuat **inti pesan**: angka, anjuran/larangan, fakta yang sedang dibahas, atau kutipan langsung.
2. Kalimatnya harus **bisa berdiri sendiri**. Kalau dipotong dari konteksnya maknanya berubah, pilih kalimat lain.
3. **Satu kalimat, 1–3 baris** per screenshot. Kalau kalimat intinya lebih dari 3 baris (mis. satu paragraf cuma satu kalimat panjang), stabilo **anak kalimat intinya saja** yang utuh maknanya, tulis teks persisnya di `pilihan.json`, dan sebut di laporan bahwa yang distabilo potongan.
4. Hindari kalimat pembuka umum ("Di era digital…"), basa-basi, atau kalimat yang cuma mengulang judul.

Memakai efek:
5. Pakai saat narasi menyebut bukti tertulis: "katanya", "menurut", "di artikel ini", angka resmi. Bukan hiasan.
6. Kalimat yang distabilo = kalimat yang **sedang diucapkan atau dibahas**. Jangan stabilo kalimat yang tidak disinggung narasi.
7. Beri waktu baca ±1 detik per baris sesudah sapuan selesai.

Memilih varian:
8. `datar`: paling jelas dibaca; pakai untuk kalimat panjang (3–4 baris) atau saat penonton perlu membaca utuh.
9. `miring-kiri/kanan`: rasa dokumenter; pakai untuk kalimat 1–2 baris yang jadi "bukti" utama. Arah miring searah posisi wajahmu di video (wajah di kiri → `miring-kanan`, supaya kertas "menghadap" ke kamu).
10. `lampu`: suasana serius/investigasi (modus penipuan, kebocoran data). Jangan untuk topik ringan.
11. `angkat`: satu kalimat pendek yang mau diingat (angka, larangan). Jangan untuk kalimat >2 baris.
12. Dalam satu video, cukup 1–2 varian. Ganti-ganti varian tiap kliping terasa ramai, bukan pro.

## 8. Dilarang
- Mengetik ulang, menyunting, atau mengarang teks artikel. Pakai screenshot asli.
- Memotong kalimat sampai maknanya berubah, atau memakai stabilo untuk klaim yang tidak ada di artikelnya.
- Memburamkan, menajamkan, atau membalik warna (dark mode) screenshot sebagai suntingan isi. (Efek fokus lensa di varian miring hanya melembutkan bagian kertas yang jauh; kalimat yang distabilo tetap tajam.)
- Memakai paragraf yang menyebut nama orang biasa, korban, atau anak.
- Mengubah angka hasil ukur di laporan.

## 9. Periksa sendiri sebelum lapor
- Tidak ada `[PERINGATAN]` soal cakupan stabilo (batas 95%), menumpang baris tetangga, atau OCR ulang (batas 90%).
- Kotak merah di `cek-<nama>.png` tepat di kalimat pilihan.
- Kalimat yang kamu pilih lolos aturan §7 dan §8.

## 10. Kalau gagal
| Gejala | Lakukan |
|---|---|
| `ffmpeg tidak ditemukan` | minta izin, pasang ffmpeg, ulangi |
| `pip` menolak (externally managed) | `python3 -m venv .venv && .venv/bin/pip install numpy pillow`, lalu jalankan skrip dengan `.venv/bin/python` |
| OCR gagal / osascript error | pastikan di Mac; jalankan lagi sekali (panggilan pertama memuat model OCR, bisa ±1 menit) |
| `teks "…" tidak ketemu` | salin kalimat persis dari `hasil/log/teks/<nama>.txt`, atau pakai nomornya |
| `[PERINGATAN]` cakupan / OCR ulang | buka `cek-<nama>.png`, sebut ke pengguna; jangan mengubah angka |
| huruf terlalu kecil | sarankan screenshot ulang dengan zoom 150–200% |

## 11. Batas
- Hanya Mac (OCR bawaan macOS). Belum ada jalur Windows/Linux.
- Artikel milik media masing-masing. Pakai secukupnya sebagai kutipan, sebutkan sumbernya di kontenmu bila perlu, dan jangan dijadikan bukti untuk klaim yang tidak ada di artikelnya.
- Suara dari video di `latar/` tidak ikut; yang ada hanya bunyi spidol.

## 12. Diuji di
| Alat | Model | OS | Tanggal | Hasil |
|---|---|---|---|---|
| (diisi sesudah uji) | | | | |
