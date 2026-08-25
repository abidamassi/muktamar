# Template Prompt: Request Strategi Trend-Following

Copy-paste blok di bawah, isi bagian `[...]`, hapus baris yang tidak relevan.
Semakin lengkap kamu isi, semakin kecil kemungkinan Claude menebak asumsi yang salah.

---

```
Buatkan saya strategi [trend-following / mean-reversion / breakout] untuk
[Bitcoin / universe multi-coin Binance USDT] di timeframe [30m].

TREND FILTER
Gunakan [SMA20>SMA50>SMA100 / EMA stack / Alligator / Donchian] sebagai
definisi arah trend. Alasan pemilihan indikator ini: [tulis logika market-nya,
bukan cuma "karena umum dipakai" - misal "SMA stack untuk konfirmasi struktur
multi-timeframe tanpa lag berlebihan dibanding EMA tunggal"].

KEKUATAN TREND
Filter pakai ADX(14), threshold [20]. Kalau ADX di bawah threshold ini,
skip entry sama sekali (regime ranging, trend filter tidak reliable).

TIMING ENTRY (opsional)
Gunakan [StochRSI / RSI pullback / Bollinger Band touch] untuk timing masuk
di dalam trend yang sudah terkonfirmasi. Threshold: [StochRSI %K < 40 untuk
long, > 60 untuk short].

EXIT / RISK
SL = [2]x ATR(14), TP = [2]x ATR(14) atau [risk-reward ratio tertentu, misal
1:1.5]. Kalau mau trailing stop, sebutkan metode: [ATR trailing / chandelier
exit / breakeven setelah X% profit].

POSITION SIZING
[Fixed fractional 1% equity per trade / fixed lot / volatility-adjusted
sizing berbasis ATR]. Sebutkan max leverage/notional cap kalau relevan.

UNIVERSE & DATA
[Single pair BTCUSDT / multi-coin dengan min volume $X juta]. Data source:
[Binance API spot / futures]. Rentang histori: [berapa tahun/bulan].

OUTPUT FORMAT
Saya butuh dua versi:
1. Python untuk Google Colab (dipakai untuk vectorized backtest portfolio-level,
   walk-forward, Monte Carlo)
2. Pine Script v5 untuk TradingView (dipakai untuk sanity check visual per-symbol
   dan strategy tester)
Ikuti style yang sudah kita pakai sebelumnya: CONFIG dict di atas, fungsi
indikator terpisah dari fungsi evaluasi, tabel output diagnostic, tanpa
fabricated angka performa.

VALIDASI YANG WAJIB DISERTAKAN
- Cek look-ahead bias: pastikan semua sinyal pakai closed bar, bukan bar
  yang masih berjalan
- Hitung transaction cost + slippage realistis untuk [spot/futures], jangan
  asumsikan cost nol
- Sertakan cara split in-sample vs out-of-sample (parameter start/end date
  yang bisa digeser)
- Kalau saya minta optimasi parameter, ingatkan saya soal overfitting kalau
  jumlah parameter yang di-tune lebih dari [2-3], dan sarankan walk-forward
  bukan single-split optimization

ANTI-OVERFITTING CHECK
Sebelum kasih saya kode, evaluasi dulu: apakah kombinasi filter ini redundan
(misal dua indikator yang mengukur hal yang sama)? Kalau ada indikator yang
kemungkinan besar overlap fungsinya dengan indikator lain, sebutkan sebelum
saya buang waktu backtest yang keliru diagnosisnya.
```

---

## Contoh terisi (referensi)

```
Buatkan saya strategi trend-following untuk Bitcoin di timeframe 30m.

TREND FILTER
SMA20 > SMA50 > SMA100. Alasan: konfirmasi struktur trend jangka pendek-menengah-
panjang selaras, mengurangi false signal dari single MA crossover.

KEKUATAN TREND
ADX(14), threshold 20.

TIMING ENTRY
StochRSI(14,14,3) %K < 40 untuk long, > 60 untuk short.

EXIT / RISK
SL 2x ATR(14), TP 2x ATR(14).

POSITION SIZING
Fixed fractional 1% equity per trade, max notional 1x equity.

UNIVERSE & DATA
Single pair BTCUSDT, Binance spot, histori 3 tahun.

OUTPUT FORMAT
Python Colab + Pine Script v5, ikuti style sebelumnya.

VALIDASI
Closed bar only, cost 0.05% taker + 0.03% slippage per sisi, sertakan
start/end date untuk walk-forward.
```

---

## Catatan pemakaian

- **Kosongkan bagian yang belum kamu putuskan** daripada asal isi. Kalau kamu
  tulis "terserah", Claude akan pilih default yang masuk akal, tapi itu artinya
  keputusan desain dibuat oleh Claude, bukan kamu. Untuk strategi yang mau
  dipakai serius, keputusan itu sebaiknya milikmu.
- **Jangan minta lebih dari 4-5 filter sekaligus** di satu strategi. Kalau kamu
  punya banyak ide indikator, minta dibandingkan satu per satu dulu, baru
  digabung setelah tahu masing-masing kontribusinya lewat diagnostic.
- Template ini tidak menjamin strategi profitable. Tujuannya memastikan kamu
  tidak lupa menyebutkan constraint yang menentukan apakah hasil backtest
  nanti bisa dipercaya atau tidak.
