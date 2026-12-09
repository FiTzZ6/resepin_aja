<?php

namespace App\Http\Controllers;

use App\Models\AlatResep;
use App\Models\BahanResep;
use App\Models\LangkahResep;
use App\Models\Rating;
use App\Models\Resep;
use App\Models\Saved;
use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;
use App\Http\Controllers\UserController;
use Inertia\Inertia;

class RecipeController extends Controller
{
    public function showRecipeNewest()
    {
        $items = DB::table('resep')
            ->leftJoin('rating', 'resep.id_resep', '=', 'rating.id_resep')
            ->join('bahan_resep', 'resep.id_resep', '=', 'bahan_resep.id_resep')
            ->select(
                'resep.id_resep',
                'resep.judul',
                'resep.gambar',
                'resep.wkt_masak',
                'resep.prs_masak',
                DB::raw('CAST(ROUND(AVG(rating.bintang), 1) AS float) as bintang'),
                DB::raw('COUNT(DISTINCT rating.id_user) as jml_bintang'),
                DB::raw('COUNT(bahan_resep.nama_bahan) as jumlah_bahan')
            )
            ->groupBy('resep.id_resep', 'resep.judul', 'resep.gambar', 'resep.wkt_masak', 'resep.prs_masak')
            ->orderBy('resep.created_at', 'desc')
            ->get();

        return $items;
    }
    public function showRecipeBest()
    {
        $items = DB::table('resep')
            ->leftJoin('rating', 'resep.id_resep', '=', 'rating.id_resep')
            ->join('bahan_resep', 'resep.id_resep', '=', 'bahan_resep.id_resep')
            ->select(
                'resep.id_resep',
                'resep.judul',
                'resep.gambar',
                'resep.wkt_masak',
                'resep.prs_masak',
                'resep.deskripsi',
                DB::raw('CAST(ROUND(AVG(rating.bintang), 1) AS float) as bintang'),
                DB::raw('COUNT(DISTINCT rating.id_user) as jml_bintang'),
                DB::raw('COUNT(bahan_resep.nama_bahan) as jumlah_bahan')
            )
            ->groupBy('resep.id_resep', 'resep.judul', 'resep.gambar', 'resep.wkt_masak', 'resep.prs_masak', 'resep.deskripsi')
            ->orderBy('bintang', 'desc')->limit(3)
            ->get();
        return $items;
    }
    public function APIshowRecipeNewest()
    {
        $resepbaru = $this->showRecipeNewest();
        return response()->json([
            'data' => $resepbaru
        ], 200);
    }
    public function APIshowRecipeBest()
    {
        $resepbest = $this->showRecipeBest();
        return response()->json([
            'data' => $resepbest
        ], 200);
    }
    public function HomePage()
    {
        $resepbest = $this->showRecipeBest();
        $resepbaru = $this->showRecipeNewest();
        return Inertia::render('Home', [
            'resepbest' => $resepbest,
            'resepbaru' => $resepbaru,
            // Angka asli untuk stat bar di Beranda
            'stats' => [
                'total_resep'    => DB::table('resep')->count(),
                'total_pengguna' => DB::table('users')->count(),
                'total_bahan'    => 32, // jumlah kelas bahan yang dikenali model CNN
            ],
        ]);
    }



    /* =====================================================================
     *  REKOMENDASI BERDASARKAN WAKTU
     *  skor_total = 0.35·kategori + 0.30·bahan + 0.20·durasi + 0.15·rating
     * ===================================================================== */

    private const BOBOT = [
        'kategori' => 0.35,
        'bahan'    => 0.30,
        'durasi'   => 0.20,
        'rating'   => 0.15,
    ];
    private const SKOR_MINIMAL   = 0.40; // resep di bawah ini tidak ditampilkan
    private const BAHAN_MAKS     = 3;    // 3 bahan cocok = nilai bahan penuh
    private const RATING_DEFAULT = 2.5;  // resep belum dirating dianggap netral (0.5)

    /**
     * Aturan tiap waktu:
     *  - rentang  : [min, max] wkt_masak (menit) yang boleh tampil
     *  - ideal    : durasi ideal (menit), makin dekat makin tinggi nilai durasi
     *  - kategori : ktg_masak yang diprioritaskan
     *  - bahan    : kata kunci bahan khas waktu tersebut
     */
    private function getWaktuConfig(int $hour): array
    {
        if ($hour >= 5 && $hour < 10) {
            return [
                'kode'         => 'pagi',
                'label'        => 'Sarapan Pagi',
                'jam_range'    => '05:00 – 09:59',
                'durasi_ideal' => '10 – 20 menit',
                'ideal'        => 15,
                'rentang'      => [0, 30],
                'kategori'     => ['makanan ringan','makanan berat', 'minuman'],
                'bahan'        => ['telur', 'nasi', 'roti', 'mie', 'sosis', 'nugget', 'kornet', 'oat', 'susu', 'pisang', 'keju'],
                'deskripsi'    => 'Cepat dan praktis sebelum beraktivitas.',
            ];
        }

        if ($hour >= 10 && $hour < 15) {
            return [
                'kode'         => 'siang',
                'label'        => 'Makan Siang',
                'jam_range'    => '10:00 – 14:59',
                'durasi_ideal' => '30 – 60 menit',
                'ideal'        => 45,
                'rentang'      => [15, 180],
                'kategori'     => ['makanan berat','minuman','snack','desert'],
                'bahan'        => ['ayam', 'daging', 'sapi', 'kambing', 'ikan', 'udang', 'cumi', 'santan', 'kentang', 'wortel', 'buncis', 'labu', 'nangka', 'sayur'],
                'deskripsi'    => 'Waktu makan utama, cocok untuk lauk lengkap, kuah, atau ungkep.',
            ];
        }

        if ($hour >= 15 && $hour < 18) {
            return [
                'kode'         => 'sore',
                'label'        => 'Camilan Sore',
                'jam_range'    => '15:00 – 17:59',
                'durasi_ideal' => '0 – 45 menit',
                'ideal'        => 45,
                'rentang'      => [0, 45],
                'kategori'     => ['snack', 'minuman','desert'],
                'bahan'        => ['tepung', 'pisang', 'singkong', 'ubi', 'jagung', 'tahu', 'tempe', 'gula merah', 'kelapa', 'cokelat', 'keju', 'jahe'],
                'deskripsi'    => 'Camilan sore: gorengan, rebusan, atau minuman hangat.',
            ];
        }

        if ($hour >= 18 && $hour < 22) {
            return [
                'kode'         => 'malam',
                'label'        => 'Makan Malam',
                'jam_range'    => '18:00 – 21:59',
                'durasi_ideal' => '10 – 60 menit',
                'ideal'        => 30,
                'rentang'      => [10, 60],
                'kategori'     => ['makanan berat','makanan ringan','minuman'],
                'bahan'        => ['ayam', 'ikan', 'telur', 'tahu', 'tempe', 'sawi', 'bayam', 'kangkung', 'brokoli', 'jamur', 'wortel', 'bakso', 'sayur'],
                'deskripsi'    => 'Praktis, tidak menguras tenaga, dan mudah dihangatkan.',
            ];
        }

        // 22:00 – 04:59
        return [
            'kode'         => 'larut',
            'label'        => 'Larut Malam',
            'jam_range'    => '22:00 – 04:59',
            'durasi_ideal' => '5 – 15 menit',
            'ideal'        => 10,
            'rentang'      => [0, 30],
            'kategori'     => ['snack', 'minuman','makanan ringan','desert'],
            'bahan'        => ['mie', 'telur', 'roti', 'susu', 'jahe', 'keju', 'sosis', 'nugget'],
            'deskripsi'    => 'Ringan dan super cepat untuk lapar tengah malam.',
        ];
    }

    private function kodeKeJam(string $kode): int
    {
        return ['pagi' => 7, 'siang' => 12, 'sore' => 16, 'malam' => 19, 'larut' => 23][strtolower($kode)] ?? 19;
    }

    private function likeBindings(array $words): array
    {
        return array_map(fn($w) => '%' . strtolower($w) . '%', $words);
    }

    /**
     * @param bool $ketat  true  = pakai filter rentang durasi + skor minimal
     *                     false = tanpa filter (dipakai untuk fallback)
     */
    private function buildRekomendasi(array $cfg, bool $ketat = true, int $limit = 16)
    {
        $b = self::BOBOT;

        // ── Agregasi bahan per resep ──
        $kondisiBahan = implode(' OR ', array_fill(0, count($cfg['bahan']), 'LOWER(nama_bahan) LIKE ?'));
        $bindBahan    = $this->likeBindings($cfg['bahan']);

        $bahanSub = DB::table('bahan_resep')
            ->select('id_resep')
            ->selectRaw('COUNT(*) as jumlah_bahan')
            ->selectRaw("SUM(CASE WHEN ($kondisiBahan) THEN 1 ELSE 0 END) as skor_bahan", $bindBahan)
            ->selectRaw("GROUP_CONCAT(DISTINCT CASE WHEN ($kondisiBahan) THEN nama_bahan END SEPARATOR ', ') as bahan_cocok", $bindBahan)
            ->groupBy('id_resep');

        // ── Agregasi rating per resep ──
        $ratingSub = DB::table('rating')
            ->select('id_resep')
            ->selectRaw('CAST(ROUND(AVG(bintang), 1) AS float) as bintang')
            ->selectRaw('COUNT(DISTINCT id_user) as jml_bintang')
            ->groupBy('id_resep');

        // ── Nilai tiap komponen (0 – 1) ──
        $kondisiKtg = implode(' OR ', array_fill(0, count($cfg['kategori']), 'LOWER(resep.ktg_masak) LIKE ?'));
        $nKategori  = "(CASE WHEN ($kondisiKtg) THEN 1 ELSE 0 END)";
        $nBahan     = '(LEAST(b.skor_bahan, ' . self::BAHAN_MAKS . ') / ' . self::BAHAN_MAKS . ')';
        $nDurasi    = '(GREATEST(0, 1 - ABS(resep.wkt_masak - ?) / ?))';
        $nRating    = '(COALESCE(r.bintang, ' . self::RATING_DEFAULT . ') / 5)';

        $inner = DB::table('resep')
            ->joinSub($bahanSub, 'b', 'b.id_resep', '=', 'resep.id_resep')
            ->leftJoinSub($ratingSub, 'r', 'r.id_resep', '=', 'resep.id_resep')
            ->select(
                'resep.id_resep',
                'resep.judul',
                'resep.gambar',
                'resep.deskripsi',
                'resep.wkt_masak',
                'resep.prs_masak',
                'resep.ktg_masak',
                'b.jumlah_bahan',
                'b.skor_bahan',
                'b.bahan_cocok',
                'r.bintang',
                DB::raw('COALESCE(r.jml_bintang, 0) as jml_bintang')
            )
            ->selectRaw("$nKategori as n_kategori", $this->likeBindings($cfg['kategori']))
            ->selectRaw("ROUND($nBahan, 3) as n_bahan")
            ->selectRaw("ROUND($nDurasi, 3) as n_durasi", [$cfg['ideal'], $cfg['ideal']])
            ->selectRaw("ROUND($nRating, 3) as n_rating");

        if ($ketat) {
            $inner->whereBetween('resep.wkt_masak', $cfg['rentang']);
        }

        // DIUBAH: filter tambahan dari chatbot ("rekomendasi malam yang mudah", "rekomendasi minuman pagi")
        // Selalu diterapkan, termasuk saat fallback, supaya permintaan user tetap dihormati.
        if (!empty($cfg['filter_ktg'])) {
            $inner->whereIn('resep.ktg_masak', $cfg['filter_ktg']);
        }
        if (!empty($cfg['filter_durasi'])) {
            $inner->whereBetween('resep.wkt_masak', $cfg['filter_durasi']);
        }

        $query = DB::query()
            ->fromSub($inner, 'x')
            ->select('x.*')
            ->selectRaw(
                'ROUND(? * n_kategori + ? * n_bahan + ? * n_durasi + ? * n_rating, 3) as skor_total',
                [$b['kategori'], $b['bahan'], $b['durasi'], $b['rating']]
            );

        $hasil = DB::query()->fromSub($query, 'y');

        if ($ketat) {
            $hasil->where('skor_total', '>=', self::SKOR_MINIMAL);
        }

        return $hasil
            ->orderByDesc('skor_total')
            ->orderByDesc('skor_bahan')
            ->limit($limit)
            ->get();
    }

    private function hitungRekomendasi(array $cfg): array
    {
        $data     = $this->buildRekomendasi($cfg);
        $fallback = false;

        if ($data->isEmpty()) {
            $data     = $this->buildRekomendasi($cfg, false);
            $fallback = true;
        }

        return [$data, $fallback];
    }

    /** GET /rekomendasi-waktu  (opsional ?waktu=pagi|siang|sore|malam|larut) */
    public function rekomendasiWaktu(Request $request)
    {
        $now  = now('Asia/Jakarta');
        $hour = $request->filled('waktu')
            ? $this->kodeKeJam($request->input('waktu'))
            : (int) $now->format('G');

        $cfg = $this->getWaktuConfig($hour);
        [$data, $fallback] = $this->hitungRekomendasi($cfg);

        return response()->json([
            'status'       => 'success',
            'data'         => $data,
            'waktu'        => $cfg['label'],
            'kode_waktu'   => $cfg['kode'],
            'jam'          => $now->format('H:i'),
            'jam_range'    => $cfg['jam_range'],
            'durasi_ideal' => $cfg['durasi_ideal'],
            'rentang'      => "{$cfg['rentang'][0]}–{$cfg['rentang'][1]} menit",
            'kategori'     => $cfg['kategori'],
            'bahan_kunci'  => $cfg['bahan'],
            'deskripsi'    => $cfg['deskripsi'],
            'bobot'        => self::BOBOT,
            'skor_minimal' => self::SKOR_MINIMAL,
            'fallback'     => $fallback,
        ], 200);
    }

    public function showRecipeSelf($id_user)
    {
        $items = DB::table('resep')
            ->join('users', 'resep.id_user', '=', 'users.id_user')
            ->join('bahan_resep', 'resep.id_resep', '=', 'bahan_resep.id_resep')
            ->leftJoin('rating', 'resep.id_resep', '=', 'rating.id_resep')
            ->where('resep.id_user', $id_user)
            ->select(
                'resep.id_resep',
                'resep.judul',
                'resep.gambar',
                'resep.wkt_masak',
                'resep.prs_masak',
                DB::raw('CAST(ROUND(AVG(rating.bintang), 1) AS float) as bintang'),
                DB::raw('COUNT(DISTINCT rating.id_user) as jml_bintang'),
                DB::raw('COUNT(bahan_resep.nama_bahan) as jumlah_bahan')
            )
            ->groupBy('resep.id_resep', 'resep.judul', 'resep.gambar', 'resep.wkt_masak', 'resep.prs_masak')
            ->get();
        return $items;
    }
    public function APIshowRecipeSelf($id_user)
    {
        $resepProfile = $this->showRecipeSelf($id_user);
        return response()->json([
            'data' => $resepProfile,
        ], 200);
    }
    public function ProfilePage($id_user, UserController $userController)
    {
        $resepProfile = $this->showRecipeSelf($id_user);
        $userProfile = $userController->showProfile($id_user);
        return Inertia::render('Profil', [
            'userProfile' => $userProfile,
            'resepProfile' => $resepProfile,
        ]);
    }



    public function showDetailRecipe($id_resep)
    {
        $resep = DB::table('resep')
            ->leftJoin('rating', 'resep.id_resep', '=', 'rating.id_resep')
            ->join('users', 'resep.id_user', '=', 'users.id_user')
            ->where('resep.id_resep', $id_resep)
            ->select(
                'resep.*',
                'users.username',
                DB::raw('COUNT(DISTINCT rating.id_user) as jml_bintang'),
                DB::raw('CAST(ROUND(AVG(rating.bintang), 1) AS float) as bintang')
            )
            ->groupBy(
                'resep.id_resep',
                'resep.judul',
                'resep.gambar',
                'resep.deskripsi',
                'resep.id_user',
                'resep.created_at',
                'resep.updated_at',
                'users.username',
                'resep.wkt_masak',
                'resep.prs_masak',
                'resep.ktg_masak'
            )
            ->first();

        $alat = DB::table('alat_resep')
            ->where('id_resep', $id_resep)
            ->get();

        $bahan = DB::table('bahan_resep')
            ->where('id_resep', $id_resep)
            ->get();

        $langkah = DB::table('langkah_resep')
            ->where('id_resep', $id_resep)
            ->orderBy('urutan')
            ->get();

        return compact('resep', 'alat', 'bahan', 'langkah');
    }
    public function APIshowDetailRecipe($id_user)
    {
        $resepDetail = $this->showDetailRecipe($id_user);
        return response()->json([
            'data' => [
                'resep' => $resepDetail['resep'],
                'alat' => $resepDetail['alat'],
                'bahan' => $resepDetail['bahan'],
                'langkah' => $resepDetail['langkah']
            ]
        ], 200);
    }
    public function DetailPage($id_user)
    {
        $resepDetail = $this->showDetailRecipe($id_user);
        return Inertia::render('Detail', [
            'resepDetail' => [
                'resep' => $resepDetail['resep'],
                'alat' => $resepDetail['alat'],
                'bahan' => $resepDetail['bahan'],
                'langkah' => $resepDetail['langkah']
            ]
        ]);
    }


    public function AddRecipePage()
    {
        return Inertia::render('TambahResep');
    }
    public function addRecipe(Request $request)
    {
        $validated = $request->validate([
            'judul' => 'required|string|max:255',
            'deskripsi' => 'required|string',
            'gambar' => 'required|image|max:2048',
            'id_user' => 'required',
            'wkt_masak' => 'required',
            'prs_masak' => 'required',
            'ktg_masak' => 'required',
            'bahan' => 'required|json',
            'jumlah' => 'required|json',
            'satuan' => 'required|json',
            'alat' => 'required|json',
            'langkah' => 'required|json',
        ]);

        $imagePath = $request->file('gambar')->store('public/recipes');

        $recipe = Resep::create([
            'judul' => $validated['judul'],
            'deskripsi' => $validated['deskripsi'],
            'id_user' => $validated['id_user'],
            'gambar' => str_replace('public/', '', $imagePath),
            'wkt_masak' => $validated['wkt_masak'],
            'prs_masak' => $validated['prs_masak'],
            'ktg_masak' => $validated['ktg_masak'],
        ]);

        $bahanList = json_decode($validated['bahan'], true);
        $jumlahList = json_decode($validated['jumlah'], true);
        $satuanList = json_decode($validated['satuan'], true);
        foreach ($bahanList as $index => $bahan) {
            BahanResep::create([
                'id_resep' => $recipe->id_resep,
                'nama_bahan' => $bahan,
                'jml_bahan' => $jumlahList[$index],
                'stn_bahan' => $satuanList[$index],
            ]);
        }

        $alatList = json_decode($validated['alat'], true);
        foreach ($alatList as $alat) {
            AlatResep::create([
                'id_resep' => $recipe->id_resep,
                'nama_alat' => $alat,
            ]);
        }

        $langkahList = json_decode($validated['langkah'], true);
        foreach ($langkahList as $index => $langkah) {
            LangkahResep::create([
                'id_resep' => $recipe->id_resep,
                'urutan' => $index + 1,
                'cara_langkah' => $langkah,
            ]);
        }
        return $request->wantsJson() ?
            response()->json(['message' => 'Upload berhasil'], 200)
            : redirect()->back()->with('success', 'Upload berhasil');
    }
    public function showSavedRecipe($id_user)
    {
        $items = DB::table('saved')
            ->join('users', 'saved.id_user', '=', 'users.id_user')
            ->join('resep', 'saved.id_resep', '=', 'resep.id_resep')
            ->join('bahan_resep', 'resep.id_resep', '=', 'bahan_resep.id_resep')
            ->leftJoin('rating', 'resep.id_resep', '=', 'rating.id_resep')
            ->where('saved.id_user', $id_user)
            ->select(
                'resep.id_resep',
                'resep.judul',
                'resep.gambar',
                'resep.wkt_masak',
                'resep.prs_masak',
                DB::raw('CAST(ROUND(AVG(rating.bintang), 1) AS float) as bintang'),
                DB::raw('COUNT(DISTINCT rating.id_user) as jml_bintang'),
                DB::raw('COUNT(bahan_resep.nama_bahan) as jumlah_bahan')
            )
            ->groupBy('resep.id_resep', 'resep.judul', 'resep.gambar', 'resep.wkt_masak', 'resep.prs_masak')
            ->get();
        return $items;
    }
    public function APIshowSavedRecipe($id_user)
    {
        $resepSaved = $this->showSavedRecipe($id_user);
        return response()->json([
            'data' => $resepSaved,
        ], 200);
    }
    public function SavedPage($id_user)
    {
        $resepSaved = $this->showSavedRecipe($id_user);
        return Inertia::render('Tersimpan', [
            'resepSaved' => $resepSaved,
        ]);
    }



    public function FilterPage()
    {
        return Inertia::render('Search');
    }


    public function filterProduk(Request $request)
    {

        if ($request->has('ids')) {
            $ids = explode(',', $request->input('ids'));

            $produk = DB::table('resep')
                ->leftJoin('rating', 'resep.id_resep', '=', 'rating.id_resep')
                ->leftJoin('bahan_resep', 'resep.id_resep', '=', 'bahan_resep.id_resep')
                ->whereIn('resep.id_resep', $ids)
                ->select(
                    'resep.id_resep',
                    'resep.judul',
                    'resep.gambar',
                    'resep.wkt_masak',
                    'resep.prs_masak',
                    DB::raw('CAST(ROUND(AVG(rating.bintang), 1) AS float) as bintang'),
                    DB::raw('COUNT(DISTINCT rating.id_user) as jml_bintang'),
                    DB::raw('COUNT(DISTINCT bahan_resep.id_bahan) as jumlah_bahan')
                )
                ->groupBy('resep.id_resep', 'resep.judul', 'resep.gambar', 'resep.wkt_masak', 'resep.prs_masak')
                ->get();

            return response()->json([
                'data' => $produk
            ]);
        }

        // 🔸 Rekomendasi waktu (dipakai chatbot) — pakai logika durasi + bahan yang sama
        if ($request->has('rekomendasi')) {
            $cfg = $this->getWaktuConfig($this->kodeKeJam($request->rekomendasi));

            // DIUBAH: rekomendasi bisa digabung kategori & waktu masak
            $ktg = array_filter((array) $request->input('ktg_masak', []));
            if ($ktg) {
                $cfg['filter_ktg'] = array_values($ktg);
            }
            $waktuList = (array) $request->input('tgl_masak', []);
            if (in_array('cepat', $waktuList) && !in_array('lama', $waktuList)) {
                $cfg['filter_durasi'] = [0, 30];
            } elseif (in_array('lama', $waktuList) && !in_array('cepat', $waktuList)) {
                $cfg['filter_durasi'] = [31, 100000];
            }

            [$resep] = $this->hitungRekomendasi($cfg);

            return response()->json([
                'data' => $resep
            ]);
        }

        $query = DB::table('resep')
            ->join('bahan_resep', 'resep.id_resep', '=', 'bahan_resep.id_resep')
            ->leftJoin('rating', 'resep.id_resep', '=', 'rating.id_resep');

        // 🔍 Filter judul resep dengan multiple keyword (mode OR)
        if ($request->filled('cari_resep')) {
            $keywords = array_map('trim', explode(',', $request->input('cari_resep')));

            $query->where(function ($q) use ($keywords) {
                foreach ($keywords as $word) {
                    $q->orWhere('resep.judul', 'like', '%' . $word . '%');
                }
            });
        }

        $userInputs = array_filter(array_map('trim', (array) $request->input('user_resep', [])));
        if (!empty($userInputs)) {
            // Bisa string (satu input) atau array (user_resep[])

            $userIds = User::where(function ($q) use ($userInputs) {
                foreach ($userInputs as $name) {
                    $q->orWhereRaw('LOWER(username) LIKE ?', ['%' . strtolower($name) . '%']);
                }
            })->pluck('id_user');

            if ($userIds->isNotEmpty()) {
                $query->whereIn('resep.id_user', $userIds);
            } else {
                return response()->json(['data' => []], 200);
            }
        }
        // 🍲 Filter kategori
        if ($request->filled('ktg_masak')) {
            $query->whereIn('resep.ktg_masak', (array) $request->input('ktg_masak'));
        }

        // 🧄 Filter berdasarkan bahan atau cari_bahan
        if ($request->filled('cari_bahan')) {
            $bahanList = array_map('trim', explode(',', $request->input('cari_bahan')));
            $query->where(function ($q) use ($bahanList) {
                foreach ($bahanList as $bahan) {
                    $q->orWhere('bahan_resep.nama_bahan', 'like', '%' . $bahan . '%');
                }
            });
        }

        // Waktu Memasak
        if ($request->filled('tgl_masak')) {
            $waktuList = (array) $request->input('tgl_masak'); // tgl_masak=cepat atau tgl_masak[]=cepat
            $query->where(function ($q) use ($waktuList) {
                foreach ($waktuList as $val) {
                    if ($val === 'cepat') {
                        $q->orWhere('resep.wkt_masak', '<=', 30);
                    } elseif ($val === 'lama') {
                        $q->orWhere('resep.wkt_masak', '>', 30);
                    }
                }
            });
        }

        // ⭐ Filter rating dari checkbox (1-5)
        if ($request->filled('rating')) {
            $ratingFilter = array_values(array_unique(array_filter(
                array_map('intval', (array) $request->input('rating')),
                fn($r) => $r >= 0 && $r <= 5
            )));
            if ($ratingFilter) {
                $placeholders = implode(',', array_fill(0, count($ratingFilter), '?'));
                // COALESCE → resep yang belum dirating dihitung 0 bintang (ikut muncul di filter "0 ★")
                $query->havingRaw("ROUND(COALESCE(AVG(rating.bintang), 0), 0) IN ($placeholders)", $ratingFilter);
            }
        }

        // ⭐ Filter rating MIN & MAX khusus request dari chatbot
        if ($request->filled('min_rating') && $request->filled('max_rating')) {
            $min = (int) $request->input('min_rating');
            $max = (int) $request->input('max_rating');
            $query->havingRaw('ROUND(AVG(rating.bintang), 0) BETWEEN ? AND ?', [$min, $max]);
        }


        // 🔹 Sorting — nilai sama dengan dropdown Search.vue; nama lama tetap didukung
        $ratingAvg = 'COALESCE(AVG(rating.bintang), 0)';
        switch ($request->input('sort')) {
            case 'rating':
            case 'rating_desc':
                $query->orderByRaw("$ratingAvg DESC")->orderBy('resep.created_at', 'desc');
                break;
            case 'rating_asc':
                $query->orderByRaw("$ratingAvg ASC");
                break;
            case 'tercepat':
                $query->orderBy('resep.wkt_masak', 'asc');
                break;
            case 'tgl_asc':
                $query->orderBy('resep.created_at', 'asc');
                break;
            case 'terbaru':
            case 'tgl_desc':
            default:
                $query->orderBy('resep.created_at', 'desc');
                break;
        }

        $produk = $query->select(
            'resep.id_resep',
            'resep.judul',
            'resep.gambar',
            'resep.wkt_masak',
            'resep.prs_masak',
            DB::raw('CAST(ROUND(AVG(rating.bintang), 1) AS float) as bintang'),
            DB::raw('COUNT(DISTINCT rating.id_user) as jml_bintang'),
            DB::raw('COUNT(bahan_resep.nama_bahan) as jumlah_bahan')
        )
            ->groupBy('resep.id_resep', 'resep.judul', 'resep.gambar', 'resep.wkt_masak', 'resep.prs_masak')
            ->get();

        return response()->json([
            'data' => $produk
        ], 200);
    }


    public function UpdatePage($id_user)
    {
        $resepDetail = $this->showDetailRecipe($id_user);
        return Inertia::render('EditResep', [
            'existingResep' => [
                'resep' => $resepDetail['resep'],
                'alat' => $resepDetail['alat'],
                'bahan' => $resepDetail['bahan'],
                'langkah' => $resepDetail['langkah']
            ]
        ]);
    }
    /**
     * Update resep.
     * DIUBAH: tidak lagi memakai relasi $resep->bahanReseps() dll. (sumber error),
     *         cek izin di luar transaksi, gambar disimpan & dihapus di disk 'public',
     *         urutan langkah tetap rapi, dan detail error ikut dikirim saat APP_DEBUG=true.
     */
    public function updateResep(Request $request)
    {
        $request->validate([
            'id_resep'  => 'required|exists:resep,id_resep',
            'judul'     => 'required|string|max:255',
            'deskripsi' => 'required|string',
            'gambar'    => 'nullable|image|max:2048',
            'wkt_masak' => 'required|integer|min:1',
            'prs_masak' => 'required|integer|min:1',
            'ktg_masak' => 'required|string',
            'bahan'     => 'required|json',
            'jumlah'    => 'required|json',
            'satuan'    => 'required|json',
            'alat'      => 'required|json',
            'langkah'   => 'required|json',
        ]);

        $resep = Resep::findOrFail($request->id_resep);

        // Cek izin SEBELUM transaksi dibuka (dulu return di dalam transaksi → transaksi menggantung)
        if ($resep->id_user != auth()->id()) {
            return response()->json([
                'status'  => 'error',
                'message' => 'Anda tidak memiliki izin untuk mengubah resep ini',
            ], 403);
        }

        try {
            DB::beginTransaction();
            $id = $resep->id_resep;

            $resep->judul     = $request->judul;
            $resep->deskripsi = $request->deskripsi;
            $resep->wkt_masak = $request->wkt_masak;
            $resep->prs_masak = $request->prs_masak;
            $resep->ktg_masak = $request->ktg_masak;

            if ($request->hasFile('gambar')) {
                // Disimpan di disk 'public' (storage/app/public), sama seperti addRecipe
                if ($resep->gambar && Storage::disk('public')->exists($resep->gambar)) {
                    Storage::disk('public')->delete($resep->gambar);
                }
                $resep->gambar = $request->file('gambar')->store('recipes', 'public');
            }
            $resep->save();

            // ── Bahan ──
            $bahan  = json_decode($request->bahan, true)  ?: [];
            $jumlah = json_decode($request->jumlah, true) ?: [];
            $satuan = json_decode($request->satuan, true) ?: [];

            BahanResep::where('id_resep', $id)->delete();
            foreach ($bahan as $i => $nama) {
                $nama = trim((string) $nama);
                if ($nama === '') continue;
                BahanResep::create([
                    'id_resep'   => $id,
                    'nama_bahan' => $nama,
                    'jml_bahan'  => $jumlah[$i] ?? '',
                    'stn_bahan'  => $satuan[$i] ?? 'Buah',
                ]);
            }

            // ── Alat ──
            AlatResep::where('id_resep', $id)->delete();
            foreach (json_decode($request->alat, true) ?: [] as $nama) {
                $nama = trim((string) $nama);
                if ($nama === '') continue;
                AlatResep::create(['id_resep' => $id, 'nama_alat' => $nama]);
            }

            // ── Langkah ──
            LangkahResep::where('id_resep', $id)->delete();
            $urutan = 1;
            foreach (json_decode($request->langkah, true) ?: [] as $cara) {
                $cara = trim((string) $cara);
                if ($cara === '') continue;
                LangkahResep::create([
                    'id_resep'     => $id,
                    'urutan'       => $urutan++,
                    'cara_langkah' => $cara,
                ]);
            }

            DB::commit();

            return response()->json([
                'status'  => 'success',
                'message' => 'Resep berhasil diperbarui',
                'data'    => $resep,
            ]);
        } catch (\Throwable $e) {
            DB::rollBack();
            report($e); // tercatat di storage/logs/laravel.log

            return response()->json([
                'status'  => 'error',
                'message' => 'Gagal memperbarui resep',
                'error'   => config('app.debug') ? $e->getMessage() : null,
            ], 500);
        }
    }
    public function deleteResep(Request $request)
    {
        $request->validate([
            'id_resep' => 'required|exists:resep,id_resep'
        ]);

        $id_resep = $request->input('id_resep');

        // DIUBAH: cek izin di luar transaksi
        $resep = Resep::findOrFail($id_resep);
        if ($resep->id_user != auth()->id()) {
            return response()->json([
                'status' => 'error',
                'message' => 'Anda tidak memiliki izin untuk menghapus resep ini'
            ], 403);
        }

        try {
            DB::beginTransaction();

            BahanResep::where('id_resep', $id_resep)->delete();
            AlatResep::where('id_resep', $id_resep)->delete();
            LangkahResep::where('id_resep', $id_resep)->delete();
            Rating::where('id_resep', $id_resep)->delete();
            Saved::where('id_resep', $id_resep)->delete();

            // DIUBAH: gambar ada di disk 'public', bukan disk default
            if ($resep->gambar && Storage::disk('public')->exists($resep->gambar)) {
                Storage::disk('public')->delete($resep->gambar);
            }

            $resep->delete();
            DB::commit();
            return response()->json([
                'status' => 'success',
                'message' => 'Resep berhasil dihapus'
            ], 200);
        } catch (\Exception $e) {
            DB::rollBack();
            return response()->json([
                'status' => 'error',
                'message' => 'Gagal menghapus resep',
                'error' => $e->getMessage()
            ], 500);
        }
    }


}