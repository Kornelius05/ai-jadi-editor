# Format `adegan.json`

Satuan panjang = mm. Sumbu z ke atas, lantai = titik terendah benda utuh. Contoh lengkap: `contoh/senter.json`.

```json
{
  "judul": "nama benda",
  "gaya":   {"latar": ["#F3EFE6", "#E3DDD0"], "aksen": "#E8572A", "garis": "#23262B", "huruf": null},
  "kamera": {"arah": 40, "tinggi": 30, "putar": 18, "dorong": 1.05, "isi": 0.62, "ikut": 0.6},
  "waktu":  {"utuh_awal": 0.8, "gerak": 0.7, "jeda": 0.9, "tahan": 2.2, "menyatu": 1.1, "utuh_akhir": 0.9},
  "langkah_detik": [4.5, 4.0, 5.0],
  "bagian": [
    {"id": "cangkang", "label": "Cangkang", "warna": "#F2F2F2", "langkah": 1, "lepas": [0, 0, 60],
     "bentuk": [{"jenis": "kotak", "ukuran": [40, 40, 30], "pusat": [0, 0, 15], "sudut": 6}]}
  ]
}
```

## Kunci utama
| Kunci | Isi | Bawaan |
|---|---|---|
| `gaya.latar` | 2 warna gradasi latar (atas → bawah) | dari `gaya.json` |
| `gaya.aksen` | warna titik label + garis sorot bagian yang sedang lepas | dari `gaya.json` |
| `gaya.garis` | warna garis tepi + teks label | `#23262B` |
| `gaya.huruf` | path berkas .ttf/.otf, atau `null` untuk huruf bawaan | `null` |
| `gaya.ukuran_huruf` | px pada lebar 1080 (≥40 supaya terbaca di HP) | 46 |
| `kamera.arah` | sudut pandang mengelilingi benda (derajat) | 40 |
| `kamera.tinggi` | sudut pandang dari atas (derajat); 25–35 terasa isometrik | 32 |
| `kamera.putar` | total geser kamera selama video (derajat), pelan | 18 |
| `kamera.dorong` | zoom pelan dari awal ke akhir (1 = tanpa) | 1.05 |
| `kamera.isi` | lebar maksimum benda terhadap bingkai (sisanya untuk label) | 0.62 |
| `kamera.ikut` | 0 = jarak kamera tetap; makin besar (maks 1), kamera makin dekat saat benda utuh dan mundur pelan saat bagian terlepas | 0.6 |
| `kanvas.area` | batas atas–bawah benda dalam px (ruang bawah untuk teks video) | [200, 1320] |
| `waktu.gerak` | lama satu bagian bergerak lepas (detik) | 0.7 |
| `waktu.jeda` | jarak mulai antar-langkah tanpa narasi (detik) | 0.9 |
| `waktu.tahan` | lama semua bagian ditahan terlepas | 2.2 |
| `langkah_detik` | opsional: lama tiap langkah mengikuti klausa narasi; jumlahnya = jumlah langkah | — |

## Bagian
| Kunci | Isi |
|---|---|
| `id` | nama pendek tanpa spasi |
| `label` | teks label (≤18 huruf); kosongkan `""` bila tidak perlu label |
| `warna` | warna bagian (hex) |
| `langkah` | urutan lepas (1, 2, 3…); bagian dengan langkah sama lepas bersamaan |
| `lepas` | geser saat terlepas [x, y, z] dalam mm; `[0,0,0]` = diam |
| `kilap` | 0 (doff) – 1 (mengilap) |
| `tembus` | 1 = padat; 0.2–0.5 = kaca/plastik bening (gambar paling akhir) |

## Bentuk
Semua bentuk punya `pusat` [x,y,z], opsional `putar` [rx,ry,rz] derajat, opsional `warna`/`kilap`/`tembus` sendiri.

| `jenis` | Kunci | Cocok untuk |
|---|---|---|
| `kotak` | `ukuran` [x,y,z], `sudut` (jari-jari sudut tegak, mm) | badan charger, PCB, kotak, chip |
| `silinder` | `jari`, `tinggi`, opsional `jari_atas` (kerucut terpancung), `sumbu` "x"/"y"/"z", `segmen` | kapasitor, baterai, tutup, pin |
| `putaran` | `profil` [[jari, z], …] dari bawah ke atas, diputar di sumbu z | botol, gelas, kepala senter, lampu |
| `bola` | `jari`, opsional `skala` [sx,sy,sz] | ujung tombol, tetesan, kepala pump |
| `prisma` | `titik` [[x,y], …] (poligon, urut keliling), `tinggi` (ekstrusi di z) | bentuk pipih khusus, pin pipih, logo-bentuk |

Tips:
- Profil `putaran` yang mulai dan berakhir di jari 0 membentuk benda pejal tertutup.
- Profil yang berbalik arah (naik lalu turun lagi) membentuk dinding berongga, contohnya reflektor di contoh senter.
- Cairan di dalam botol bening: buat `putaran` cairan sedikit lebih kecil dari botol, padat. Botolnya diberi `tembus` 0.3.
