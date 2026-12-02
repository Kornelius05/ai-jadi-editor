# Jurus #3 · Stabilo kalimat kunci di kliping artikel

Isi folder ini bisa dipakai agen AI untuk membuat efek kliping artikel: **screenshot paragraf muncul, kamera mendorong pelan, lalu stabilo kuning tergambar menyapu kalimat kuncinya**, baris demi baris, dengan bunyi spidol. Agen bisa memilih sendiri kalimat paling penting di tiap screenshot. Hasilnya video 9:16 ±3 detik per screenshot, siap ditempel ke kontenmu.

## Cara pakai (3 langkah)
1. **Masukkan screenshot paragraf** ke folder `screenshot/` (1–10 berkas). Urutan nama berkas = urutan muncul.
2. **Buka folder ini** di alat AI-mu (lihat "Alat yang bisa dipakai").
3. **Ketik satu kalimat**, misalnya:

   > Stabiloin kalimat paling penting di tiap screenshot di folder ini, ikutin skill di folder ini.

   Mau kalimat tertentu? Sebut saja: "di screenshot 01 stabiloin kalimat soal verifikasi dua langkah".

Video jadi di folder `hasil/`.

## Cara ambil screenshot yang bagus
- Buka artikelnya di laptop, **zoom 150–200%** (Ctrl/Cmd +), lalu screenshot **satu paragraf** saja (tanpa iklan, foto, logo).
- Latar terang. Hindari mode gelap.
- 4–10 baris paling enak. Paragraf yang kepanjangan bikin hurufnya kecil di HP.
- Screenshot buram atau hurufnya kekecilan akan ditolak otomatis, dan alasannya disebut di laporan.

## Tempel langsung di videomu (opsional)
Taruh satu video atau foto (mis. potongan video talking head-mu) di folder `latar/`. Kliping akan menempel di atasnya, bukan di latar gelap.

## Varian versi pro
Selain gaya dasar, ada 4 varian gerak yang terasa lebih dokumenter. Tinggal sebut di kalimatmu, mis. "pakai varian lampu" atau "bikin semua variasinya":
- **miring-kiri / miring-kanan**: kertas dilihat dari samping, kamera menyusuri kalimat, bagian jauh melembut seperti fokus lensa.
- **lampu**: ruangan gelap, sorot lampu hangat berjalan mengikuti stabilo dan berhenti di kalimatnya.
- **angkat**: kalimatnya terangkat dari kertas dengan bayangan.
"Semua variasi" juga membuat satu video berisi semua varian berdampingan, biar gampang milih.

## Gaya milikmu (opsional)
`gaya.json` sudah siap pakai. Mau beda dari orang lain? Ganti:
- `latar`, `stabilo`: warna (kode hex).
- `mulai_stabilo_dtk`: detik stabilo mulai. Samakan dengan detik kalimatnya mulai diucapkan di narasimu.
- `redup`: seberapa pudar teks lain sesudah distabilo (0 = tidak pudar).
- `varian`: gaya gerak bawaan (`datar`, `miring-kiri`, `miring-kanan`, `lampu`, `angkat`).

## Alat yang bisa dipakai
| Alat | Cara buka | Catatan |
|---|---|---|
| Claude Code (app atau terminal) | buka folder ini sebagai folder proyek | skill terbaca dari `.claude/skills/` |
| Antigravity | buka folder ini | baca `AGENTS.md` |
| OpenCode / alat lain | buka folder ini | baca `AGENTS.md`; skill ada di `.agents/skills/` |

Folder yang namanya diawali titik (`.claude`, `.agents`) tersembunyi di Finder. Itu normal, jangan dihapus.

## Yang dibutuhkan di laptop
- **Mac.** Skill ini membaca teks dengan OCR bawaan macOS. Belum jalan di Windows/Linux.
- Python 3.9 ke atas, dengan paket `numpy` dan `pillow`.
- ffmpeg.

Belum punya? Agen akan mengecek dan **minta izin dulu** sebelum memasang. Kalau mau pasang sendiri: `pip install numpy pillow`, lalu ffmpeg lewat Homebrew atau situs resminya.

## Kalau error
Salin pesan error-nya ke agen, lalu ketik:

> perbaiki error ini di laptop saya, jelaskan dulu apa yang mau kamu ubah

## Batas jujur
- Artikel milik media masing-masing. Pakai secukupnya sebagai kutipan, sebut sumbernya bila perlu, dan jangan dijadikan bukti untuk klaim yang tidak ada di artikelnya.
- Jangan pakai paragraf yang menyebut nama orang biasa, korban, atau anak.

## Diuji di
| Alat | Model | OS | Tanggal | Hasil |
|---|---|---|---|---|
| (diisi sesudah uji) | | | | |
