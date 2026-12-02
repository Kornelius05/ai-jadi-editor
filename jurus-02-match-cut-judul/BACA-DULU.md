# Jurus #2 · Match cut satu kata di banyak judul

Isi folder ini bisa dipakai agen AI untuk membuat efek gaya dokumenter: **judul berita gonta-ganti cepat, tapi satu kata yang sama diam terkunci di tengah dan distabilo**, lalu mendarat pas kata itu diucapkan. Hasilnya video 9:16 ±3–4 detik yang siap ditempel ke kontenmu.

## Cara pakai (3 langkah)
1. **Masukkan screenshot judul** ke folder `screenshot/` (8–12 judul paling enak). Urutan nama berkas = urutan muncul. Berkas terakhir = judul tempat mendarat.
2. **Buka folder ini** di alat AI-mu (lihat "Alat yang bisa dipakai").
3. **Ketik satu kalimat**, misalnya:

   > Bikinin match cut kata Viral dari screenshot di folder ini, ikutin skill di folder ini.

Video jadi di folder `hasil/`.

## Cara ambil screenshot judul yang bagus
- Buka artikelnya di laptop, **zoom 200%** (Ctrl/Cmd +), lalu screenshot **bagian judulnya saja** (tanpa logo, foto, tanggal).
- Latar terang. Hindari mode gelap.
- Kata yang mau dikunci muncul **sekali**, sebaiknya di **tengah baris** (bukan di ujung).
- Pilih judul dari media yang berbeda-beda, supaya hurufnya beragam.
- Screenshot buram atau kekecilan akan ditolak otomatis, dan alasannya disebut di laporan.

## Gaya milikmu (opsional)
`gaya.json` sudah siap pakai. Mau beda dari orang lain? Ganti:
- `latar`, `stabilo`, `aksen`: warna (kode hex).
- `pendaratan_dtk`: detik kata berhenti. Samakan dengan detik kata kunci diucapkan di narasimu.

## Alat yang bisa dipakai
| Alat | Cara buka | Catatan |
|---|---|---|
| Claude Code (app atau terminal) | buka folder ini sebagai folder proyek | skill terbaca dari `.claude/skills/` |
| Antigravity | buka folder ini | baca `AGENTS.md` |
| OpenCode / alat lain | buka folder ini | baca `AGENTS.md`; skill ada di `.agents/skills/` |

Folder yang namanya diawali titik (`.claude`, `.agents`) tersembunyi di Finder. Itu normal, jangan dihapus.

## Yang dibutuhkan di laptop
- **Mac.** Skill ini membaca teks judul dengan OCR bawaan macOS. Belum jalan di Windows/Linux.
- Python 3.9 ke atas, dengan paket `numpy` dan `pillow`.
- ffmpeg.

Belum punya? Agen akan mengecek dan **minta izin dulu** sebelum memasang. Kalau mau pasang sendiri: `pip install numpy pillow`, lalu ffmpeg lewat Homebrew atau situs resminya.

## Kalau error
Salin pesan error-nya ke agen, lalu ketik:

> perbaiki error ini di laptop saya, jelaskan dulu apa yang mau kamu ubah

## Batas jujur
- Judul berita milik media masing-masing. Pakai secukupnya sebagai kutipan, dan jangan dijadikan bukti untuk klaim yang tidak ada di judulnya.
- Jangan pakai judul yang menyebut nama orang biasa, korban, atau anak.

## Diuji di
| Alat | Model | OS | Tanggal | Hasil |
|---|---|---|---|---|
| (diisi sesudah uji) | | | | |
