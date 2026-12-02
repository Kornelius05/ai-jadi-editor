---
name: match-cut-judul
description: Bikin efek match cut satu kata dari banyak screenshot judul (berita, artikel, postingan). Judul gonta-ganti makin cepat, satu kata yang sama diam terkunci di tengah dan distabilo, lalu mendarat dan dikunci. Hasilnya MP4 9:16 dengan bunyi tik. Pakai saat pengguna minta match cut kata, montase judul berita, efek "semua orang ngomongin ini", atau kata yang sama di banyak judul.
---

# Match cut satu kata di banyak judul

## 1. Hasil
Video MP4 9:16 (1080×1920, 30 fps), ±3–4 detik:
- latar gelap, satu jendela kartu terang di tengah, garis progres di bawahnya (satu segmen per screenshot);
- tiap kartu = screenshot judul asli yang diperbesar, kata kuncinya **diam di posisi dan ukuran yang sama** dan distabilo;
- kartu berganti makin cepat (±6 → 2 bingkai per kartu), kamera mendorong pelan;
- di detik pendaratan, kartu terakhir berhenti, kata berdenyut, siku pengunci menjepit kata, bunyi dentum.

Ruang di atas jendela sengaja kosong untuk judul videomu.

Keluaran di `hasil/`:
- `match-cut-<kata>.mp4`: video jadi.
- `match-cut-<kata>-cek.mp4`: video yang sama dengan garis bantu, untuk membuktikan katanya diam.
- `log/lembar-deteksi.png`: tiap screenshot dengan kotak kuning di kata yang ditemukan.
- `log/lembar-hasil.png`, `log/tumpuk.png` (semua kartu ditumpuk: kata tajam, sisanya berbayang).
- `log/laporan.json`: posisi kata tiap screenshot, jadwal potong, hasil ukur ulang, dan waktu kerja.

## 2. Bahan dari pengguna
- **Wajib:** screenshot judul di folder `screenshot/` (minimal 3, idealnya 8–12) dan kata yang dikunci (biasanya disebut di kalimat pengguna, mis. "kata Viral").
- Urutan kartu = urutan nama berkas. Kartu terakhir = kartu tempat mendarat.

## 3. Prasyarat dan aman
1. Jalankan `python3 .claude/skills/match-cut-judul/skrip/matchcut.py cek`.
2. Kalau ada yang belum terpasang, **jelaskan apa yang akan dipasang dan minta izin dulu**. Biasanya `pip install numpy pillow`; ffmpeg lewat pengelola paket sistem.
3. Skill ini memakai OCR bawaan macOS, jadi **hanya jalan di Mac**. Di Windows/Linux, bilang terus terang ke pengguna, jangan mengakali.
4. Kerja hanya di folder proyek ini. Jangan menyentuh berkas lain di komputer pengguna.

## 4. Gaya
Skrip membaca `gaya.json` di folder utama (warna latar, stabilo, aksen, detik pendaratan, dll.). Isinya sudah siap pakai.
- **Jangan bertanya soal gaya** kalau pengguna tidak menyinggungnya. Pakai `gaya.json` apa adanya, lalu di laporan sebut bahwa warna dan detik pendaratan bisa diubah di sana.
- Kalau pengguna menyebut warna atau detik tertentu, ubah `gaya.json` sesuai permintaannya.

## 5. CARA
1. **Tentukan kata.** Ambil dari kalimat pengguna, persis dengan huruf besar-kecilnya (mis. `Viral`). Kalau pengguna tidak menyebut kata, jalankan `python3 .claude/skills/match-cut-judul/skrip/matchcut.py kata-bersama`, lalu tanya pengguna sekali dengan menawarkan kata teratas.
2. **Buat:**
   `python3 .claude/skills/match-cut-judul/skrip/matchcut.py buat --kata "<kata>"`
   Satu perintah ini sudah mendeteksi, mensejajarkan, merender, dan mengukur ulang hasilnya. Di laptop biasa ±15–40 detik.
3. **Lihat sendiri** `hasil/log/lembar-deteksi.png`: kotak kuning harus tepat di kata kunci di tiap screenshot yang dipakai. Lalu lihat `hasil/log/lembar-hasil.png`.
4. Screenshot yang ditolak skrip (buram, terlalu kecil, katanya tidak ada) **tidak usah diperbaiki sendiri**. Cukup sebut di laporan beserta alasannya. Berhenti dan tanya hanya bila yang tersisa kurang dari 3.
5. **Lapor** ke pengguna dalam beberapa baris: path video, jumlah kartu dipakai dan ditolak (dengan alasan), detik pendaratan, hasil ukur (geser kata maks dalam px, beda tinggi maks dalam %), dan lama kerja dari `laporan.json`.

Jangan merender ulang tanpa alasan, dan jangan mengubah skrip kecuali ada error.

## 6. Waktu dan narasi
- `pendaratan_dtk` = detik kata berhenti dan dikunci. Samakan dengan detik kata kunci diucapkan di narasi (mis. saat nama produk atau kata kunci disebut).
- Kalau pengguna menyebut detiknya ("mendarat di detik 2,5"), ubah `pendaratan_dtk` di `gaya.json` sebelum `buat`.
- Jumlah putaran dan ritme dihitung otomatis supaya kartu terakhir jatuh tepat di detik itu.

## 7. KAPAN (aturan rasa)
1. Pakai untuk pesan **"semua orang lagi ngomongin hal yang sama"**: tren, isu ramai, pola yang berulang. Bukan hiasan.
2. Kata yang dikunci = **inti pesan**, dan muncul di semua judul. Satu kata pendek paling kuat.
3. **8–12 judul** dari sumber berbeda. Makin beragam hurufnya, makin terasa "di mana-mana".
4. Taruh di **pembuka** (menahan jempol) atau saat narasi bilang "di mana-mana / semua orang". Mendarat pas kata kunci diucapkan.
5. Judul yang paling gampang dibaca taruh di **pertama dan terakhir**. Dua kartu itu yang paling lama terlihat.

## 8. Dilarang
- Mengarang, mengetik ulang, atau menyunting judul. Pakai screenshot asli.
- Memburamkan, menajamkan, atau membalik warna (dark mode) screenshot.
- Memakai judul yang menyebut nama orang biasa, korban, atau anak, atau judul tentang musibah, sebagai bahan efek.
- Menambah teks atau stiker di dalam kartu.
- Mengubah angka hasil ukur di laporan.

## 9. Periksa sendiri sebelum lapor
- Tidak ada `[PERINGATAN]` soal geser kata (batas 3 px), beda tinggi (batas 3%), atau beda terang latar (batas 5%).
- Kotak kuning di lembar deteksi tepat di kata kunci.
- Bingkai terakhir di lembar hasil = kartu terakhir yang dijepit siku.

## 10. Kalau gagal
| Gejala | Lakukan |
|---|---|
| `ffmpeg tidak ditemukan` | minta izin, pasang ffmpeg, ulangi |
| `pip` menolak (externally managed) | `python3 -m venv .venv && .venv/bin/pip install numpy pillow`, lalu jalankan skrip dengan `.venv/bin/python` |
| OCR gagal / osascript error | pastikan di Mac; jalankan lagi sekali (panggilan pertama memuat model OCR, bisa ±1 menit) |
| kata tidak terbaca di satu screenshot | biasanya huruf terlalu kecil atau bergaya; biarkan ditolak dan sebut di laporan |
| `[PERINGATAN]` geser kata | buka `lembar-deteksi.png`, cari screenshot yang kotaknya meleset, sebut ke pengguna; jangan mengubah angka |
| terang latar beda >5% | ada screenshot berlatar gelap/berwarna; sarankan diganti yang berlatar terang |

## 11. Batas
- Hanya Mac (OCR bawaan macOS). Belum ada jalur Windows/Linux.
- Judul berita milik media masing-masing. Pakai secukupnya sebagai kutipan, dan jangan dijadikan bukti untuk klaim yang tidak ada di judulnya.

## 12. Diuji di
| Alat | Model | OS | Tanggal | Hasil |
|---|---|---|---|---|
| (diisi sesudah uji) | | | | |
