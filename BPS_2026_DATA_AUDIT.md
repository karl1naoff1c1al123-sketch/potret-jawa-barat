# Audit kualitas ekstrak BPS Jawa Barat 2026

Tanggal audit: 31 Desember 2026

## Ringkasan

Audit dilakukan terhadap `data/processed/bps_2026/observations.csv` dan dua PDF sumber resmi. Dataset manual tidak diubah dan sumber aktif halaman analisis utama tetap dataset manual.

| Ukuran | Hasil |
|---|---:|
| Nomor tabel BPS yang diekstrak | 20 |
| Ekstrak tabel menurut kunci dataset | 24 |
| Seri indikator-tabel | 60 |
| Observasi tersimpan | 4.206 |
| Sel numerik berstatus normal | 3.838 |
| Sel yang memang kosong/tidak tersedia di sumber | 362 |
| Nilai dengan format desimal titik yang perlu tinjauan | 4 |
| Observasi berkonflik antar-publikasi | 2 |
| Ketidakcocokan sel sumber, nilai hasil normalisasi, atau metadata pada rekonsiliasi | 0 |
| Ketidakcocokan nama wilayah pada tabel regional | 0 |

Status ekstraksi tetap `passed_with_warnings`. Dua nilai yang berkonflik dan empat nilai berformat tidak lazim tidak dimasukkan ke visualisasi numerik.

## Sumber dan metode pemeriksaan

Sumber yang diaudit:

1. [Provinsi Jawa Barat Dalam Angka 2026](https://jabar.bps.go.id/id/publication/2026/02/27/2f027354da10870634aa1648/provinsi-jawa-barat-dalam-angka-2026.html), nomor publikasi `32000.26003`.
2. [Statistik Daerah Provinsi Jawa Barat 2026](https://jabar.bps.go.id/id/publication/2026/09/28/0df044e45e8771a2d46bd523/statistik-daerah-provinsi-jawa-barat-2026.html), nomor publikasi `32000.26039`.

Hash kedua PDF cocok dengan manifest provenance. Untuk setiap observasi, halaman PDF dibuka kembali dan baris/kolom sumber dicocokkan dengan `source_value`, lalu nilai dinormalisasi ulang dan dibandingkan dengan `value`. Pemeriksaan ini menghasilkan 4.206/4.206 kecocokan teks sel dan nilai, tanpa perbedaan metadata indikator, satuan, wilayah, tahun/periode, atau halaman.

Ini adalah rekonsiliasi programatik terhadap tabel PDF menggunakan ekstraksi tabel PDF; bukan pemeriksaan visual/double-entry manual atas seluruh 4.206 sel. Nilai yang gagal dibaca atau yang format sumbernya meragukan tetap ditandai, tidak ditebak.

Provenance setiap baris dapat ditelusuri melalui `source_id`, nomor dan kunci tabel, nama PDF, halaman PDF, serta teks nilai sumber. URL publikasi, nomor publikasi, tanggal rilis/revisi, dan hash PDF tersedia di `data/provenance_bps_2026.json`.

## Konsistensi indikator dan wilayah

- Nama dan kode indikator, satuan, periode observasi, serta nomor halaman pada setiap baris konsisten dengan pemetaan tabel ekstraksi.
- Seluruh nama 27 kabupaten/kota cocok dengan daftar wilayah dan properti `kab_kota` pada GeoJSON dashboard.
- Tidak ada kelompok indikator-periode yang kehilangan baris identitas wilayah kabupaten/kota. Namun, keberadaan baris wilayah tidak selalu berarti nilainya tersedia: terdapat **27 kombinasi indikator-periode regional** dengan kurang dari 27 nilai numerik terverifikasi.
- Tabel kemiskinan provinsi 4.6.1 memang hanya berisi Jawa Barat, sehingga tidak dinilai sebagai tabel 27 kabupaten/kota.
- Satuan pada perbandingan manual cocok untuk pasangan yang dibandingkan: PDRB `ribu rupiah`, IPM `poin`, kemiskinan `persen`, dan penduduk `orang`.

## Data yang lolos pemeriksaan sel sumber

Nilai berikut cocok dengan sel tabel PDF dan metadata ekstraknya. Kelayakan di bawah ini tetap berlaku **per indikator dan periode**, bukan sebagai klaim bahwa seluruh tabel terkait lengkap:

- PDRB per kapita harga berlaku, harga konstan 2010, dan pertumbuhannya: 2021–2025, 27 wilayah. Angka 2024 berstatus sementara dan 2025 sangat sementara menurut publikasi.
- IPM: 2022–2025, 27 wilayah; catatan metodologi tabel mengenai UHH hasil Long Form SP2020 untuk 2020–2023 harus ikut ditampilkan.
- Persentase penduduk miskin kabupaten/kota: 2024–2025, 27 wilayah.
- Keluhan kesehatan: 2021–2025; sanitasi layak: 2020–2025; air minum layak: 2022–2025; masing-masing 27 wilayah.
- Fasilitas pendidikan dalam Podes: 2021, 2024, dan 2025 untuk SD, SMP, SMA, SMK, serta perguruan tinggi; 27 wilayah.
- Penduduk dan indikator turunannya pada Tabel 3.1.1 memiliki periode sesuai tabel (2020, 2025, 2026; pertumbuhan berupa periode antar-sensus/proyeksi). Angka penduduk 2025–2026 adalah proyeksi.
- Komponen IPM Tabel 4.6.6: 2024–2025, 27 wilayah.
- Seri kemiskinan provinsi Tabel 4.6.1 memiliki periode Maret/September 2017–2025, kecuali September 2023 yang tidak dihitung. Seri ini hanya untuk tingkat provinsi.
- Tabel 4.1.15, 4.3.8, dan 4.3.9 memiliki cakupan regional lengkap pada periode yang tercantum di publikasi.

## Data yang masih perlu diperiksa

### Nilai sumber berformat tidak lazim

Empat nilai Tabel 11.3 tahun 2024 dipertahankan sesuai teks sumber, tetapi belum dianggap numerik terverifikasi dan dikecualikan dari grafik/peta:

- Kuningan, pengeluaran bukan makanan: `534.19`
- Indramayu, pengeluaran makanan: `852.44`
- Kota Cirebon, pengeluaran makanan: `764.04`
- Jawa Barat, pengeluaran bukan makanan: `829.19`

### Sel sumber kosong

Sebanyak 362 sel berstatus `missing_in_source`; nilainya tidak diisi. Jumlah tersebut terutama berasal dari TPT/TPAK Februari, Jamkesda, kategori fasilitas kesehatan tertentu, dan beberapa produksi telur/susu. TPT/TPAK kabupaten/kota pada Februari 2024 dan 2025 sama sekali tidak memiliki nilai numerik; periode Agustus tersedia.

Tabel 4.2.1 tidak mencantumkan sitasi sumber data terpisah pada halaman tabel yang diekstrak. Nilai dan cakupannya cocok dengan sel PDF, tetapi asal metodologis di balik tabel perlu ditelusuri sebelum menjadikannya indikator analisis utama.

Nilai produksi 2025 pada Tabel 5.5.10 juga diberi catatan sementara di publikasi.

## Konflik antar-publikasi

`cross_table_overlap_audit.csv` memuat 54 pasangan tumpang-tindih rasio jenis kelamin antara Tabel 3.1.1 dan Lampiran 4: 53 sama dan 1 berbeda.

| Wilayah | Periode | Tabel 3.1.1 / DDA | Lampiran 4 / Statistik Daerah | Status |
|---|---:|---:|---:|---|
| Kota Banjar | 2025 | 100,72 | 100,70 | Konflik |

Kedua nilai mentah tetap disimpan. Baris terkait diberi status `cross_table_conflict` dan **tidak digunakan pada grafik/peta**. Tidak ada publikasi yang dipilih sebagai pemenang otomatis.

## Perbandingan dengan dataset manual

`manual_comparison.csv` berisi 324 pasangan; seluruhnya sama dan satuannya cocok:

| Indikator | Pasangan sama | Periode |
|---|---:|---|
| PDRB per kapita harga berlaku | 135 | 2021–2025 |
| IPM | 108 | 2022–2025 |
| Kemiskinan | 54 | 2024–2025 |
| Jumlah penduduk | 27 | 2025 |

Kecocokan nilai tidak membuktikan bahwa seluruh metadata, sumber awal, dan definisi pada dataset manual lama identik dengan publikasi BPS. Provenance dataset manual lama belum lengkap, sehingga perbandingan ini belum menjadi dasar tunggal untuk menghapus atau menimpa arsip manual.

## Kelengkapan nilai numerik untuk 27 wilayah

Semua kelompok regional memiliki 27 baris nama wilayah, tetapi kombinasi berikut belum memiliki 27 nilai numerik terverifikasi:

| Indikator | Periode | Nilai numerik tersedia |
|---|---|---:|
| Rasio jenis kelamin, Tabel 3.1.1 dan Lampiran 4 | 2025 | 26/27 pada masing-masing tabel; satu konflik |
| TPT dan TPAK | Februari 2024 dan Februari 2025 | 0/27 untuk setiap indikator-periode |
| Jamkesda | 2024; 2025 | 8/27; 3/27 |
| Rumah sakit bersalin | 2021; 2024; 2025 | 14/27; 11/27; 0/27 |
| Poliklinik | 2025 | 0/27 |
| Puskesmas pembantu | 2025 | 26/27 |
| Klinik utama | 2021; 2024 | 0/27; 0/27 |
| Telur ayam petelur | 2024; 2025 | 26/27; 26/27 |
| Telur itik manila | 2024; 2025 | 19/27; 18/27 |
| Telur puyuh | 2024; 2025 | 22/27; 22/27 |
| Susu sapi perah | 2024; 2025 | 22/27; 22/27 |
| Susu kambing perah | 2024; 2025 | 12/27; 12/27 |
| Pengeluaran makanan | 2024 | 25/27; dua nilai ditandai untuk tinjauan |
| Pengeluaran bukan makanan | 2024 | 26/27; satu nilai ditandai untuk tinjauan |

## Kesiapan penggunaan saat audit

- Halaman **Data BPS resmi** memuat data berdasarkan tabel dan periode sumber. Peta serta peringkat hanya muncul bila tersedia 27 nilai numerik dan nama wilayah cocok dengan peta. Tren wilayah hanya memakai nilai berstatus `numeric`; nilai kosong, desimal yang ditandai, dan konflik dikecualikan.
- Halaman BPS menyediakan tabel sumber, status nilai, halaman PDF, dan ekspor hasil filter.
- Halaman analisis utama, peringkat, klaster, dan fitur analisis yang sudah ada masih membaca dataset manual melalui `data/processed/jabar_2021_2025.csv`. Audit ini tidak mengubah sumber tersebut.
- Hitungan fasilitas/desa adalah hitungan, bukan persentase atau angka per kapita; jangan gabungkan langsung ke klaster atau regresi tanpa rancangan unit/normalisasi yang disetujui. Periode semiannual dan periode antar-sensus juga tidak boleh diperlakukan sebagai tahun tahunan.

## Integrasi beranda setelah audit

Dashboard utama kini menggunakan empat indikator prioritas yang direkomendasikan di bawah setelah memeriksa ulang hash/provenance, satuan, cakupan 27 kabupaten/kota, periode, dan pasangan pembanding manual yang tersedia. Nilai manual dan sumber data global tidak ditimpa atau digabungkan.

Peta dan peringkat hanya ditawarkan untuk periode dengan 27 wilayah bernilai numerik dan status sumber yang layak. IPM 2021 tidak ditampilkan; PDRB 2024 diberi label sementara dan 2025 sangat sementara; jumlah penduduk 2025 diberi label proyeksi. PDRB pada kartu “Seluruh Jawa Barat” ditampilkan sebagai rata-rata aritmetika 27 kabupaten/kota karena tabel regional 13.2.5 tidak menyediakan baris provinsi, dan tidak disebut sebagai angka agregat resmi provinsi.

Keluhan kesehatan, sanitasi layak, air minum layak, fasilitas pendidikan, TPT, dan TPAK tersedia di pilihan peta/peringkat/tren hanya untuk periode yang lengkap; TPT/TPAK dibatasi pada periode Agustus. Tabel 4.2.1, konflik, dan nilai berstatus tinjauan tidak ditambahkan ke visualisasi Dashboard. Halaman analisis lama tetap menggunakan dataset manual yang tidak berubah.

## Rekomendasi

1. **Kandidat transisi untuk indikator utama, setelah persetujuan dan pencatatan definisi dataset manual:** PDRB per kapita 2021–2025 (sertakan label sementara untuk 2024–2025), IPM 2022–2025 (jangan mengisi 2021), kemiskinan 2024–2025, dan penduduk 2025 (beri label proyeksi). Nilai pada irisan manual–BPS cocok, tetapi manual tidak boleh ditimpa otomatis.
2. **Layak untuk integrasi tematik per periode:** keluhan kesehatan, akses sanitasi, akses air minum, fasilitas pendidikan, BPJS, garis/jumlah/tingkat kemiskinan kabupaten/kota, komponen IPM, dan seri PDRB. Terapkan hanya pada periode dengan 27 nilai numerik dan tampilkan satuan/catatan sumber.
3. **Integrasikan secara selektif:** TPT/TPAK Agustus; kategori fasilitas kesehatan yang lengkap; produksi telur ayam buras dan telur itik; serta periode 2025 pada pengeluaran yang lengkap. Jangan menampilkan periode/seri yang tidak mencapai 27 nilai numerik sebagai peta/peringkat lengkap.
4. **Tahan sampai tinjauan selesai:** rasio jenis kelamin 2025 yang berkonflik, empat nilai Tabel 11.3, kategori dengan banyak sel kosong, dan indikator Tabel 4.2.1 sampai sitasi sumber/metodologinya ditemukan.
5. Jangan gabungkan semua indikator ke analisis klaster/regresi lama sekaligus. Masing-masing memiliki satuan, periode, definisi, dan kelengkapan berbeda; perlu skema analisis terpisah.

Pada tahap audit, dataset manual, arsip manual, dan sumber aktif tidak diubah. Integrasi beranda setelah audit hanya mengubah sumber khusus halaman Dashboard; arsip dan halaman analisis lama tetap memakai data manual.
