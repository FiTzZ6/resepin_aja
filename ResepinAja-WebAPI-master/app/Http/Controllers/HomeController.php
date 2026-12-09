<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;

class HomeController extends Controller
{
    /**
     * Logika rekomendasi ada di RecipeController::rekomendasiWaktu()
     * (skor berbobot: kategori + bahan + durasi + rating).
     * Method ini hanya meneruskan, supaya route lama yang masih
     * mengarah ke HomeController tetap memakai logika yang sama.
     */
    public function rekomendasiWaktu(Request $request, RecipeController $recipe)
    {
        return $recipe->rekomendasiWaktu($request);
    }
}