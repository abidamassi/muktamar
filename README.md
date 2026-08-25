# Demo Screener

Kumpulan tools screener dan strategi trend-following untuk Binance USDT
spot, timeframe 30m. Repo ini berisi tiga bagian: notebook Python untuk
riset/backtest portfolio-level, Pine Script untuk sanity check visual dan
strategy tester di TradingView, dan template prompt untuk minta variasi
strategi baru.

> **Disclaimer On**
> Materi ini untuk tujuan edukasi dan riset kuantitatif, bukan rekomendasi
> jual/beli aset apa pun. Performa historis dari backtest tidak menjamin
> hasil di masa depan. Tidak ada jaminan strategi ini profitable setelah
> memperhitungkan biaya transaksi, slippage, dan kondisi pasar nyata.
> Selalu lakukan validasi out-of-sample dan walk-forward sebelum
> menggunakan sinyal apa pun untuk keputusan trading nyata. Bukan nasihat
> keuangan.

---

## Isi repo

```
notebooks/demo_screener.ipynb        Screener Python untuk Google Colab
pine/demo_screener_strategy.pine     Strategi Pine Script v5 untuk TradingView
prompts/prompt_template_strategi.md  Template prompt untuk request strategi baru
```

## 1. Notebook Colab

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/GANTI_USERNAME/GANTI_REPO/blob/main/notebooks/demo_screener.ipynb)

*(ganti `GANTI_USERNAME/GANTI_REPO` di link atas dengan username dan nama
repo GitHub kamu setelah di-upload, badge tidak akan berfungsi sebelum itu)*

Screener yang scan seluruh universe USDT spot Binance dengan volume di atas
threshold, lalu evaluasi tiap coin terhadap kondisi berikut:

**Long**
- SMA20 > SMA50 > SMA100
- ADX(14) > 20
- StochRSI %K < 40
- Close > EMA100

**Short**: kebalikan dari semua kondisi di atas.

**TP/SL**: 2x ATR(14) Wilder, simetris.

Cara pakai: klik badge di atas, atau upload manual notebook ke Colab, lalu
`Runtime > Run all`. Ubah parameter di cell `CONFIG` tanpa perlu sentuh
cell lain.

Cell diagnostic di bagian bawah run menunjukkan berapa banyak kandidat
yang lolos MA stack + ADX + StochRSI tapi digugurkan hanya oleh filter
EMA100. Kalau angkanya kecil dan konsisten, filter itu kemungkinan
redundan terhadap MA stack dan bisa dipertimbangkan untuk dibuang.

## 2. Pine Script (TradingView)

Logika yang sama, diporting jadi Pine Script v5 dengan `strategy()` supaya
bisa langsung dipakai di Strategy Tester TradingView. Fitur tambahan yang
tidak ada di versi screener Python:

- Fixed fractional position sizing (risk % equity per trade, dengan cap
  notional supaya tidak diam-diam jadi leverage)
- Input window backtest (start/end date) untuk split in-sample /
  out-of-sample
- Toggle on/off untuk filter EMA100
- Info panel dan alert condition

Cara pakai: buka Pine Editor di TradingView, paste isi
`pine/demo_screener_strategy.pine`, Save, Add to Chart. Detail
langkah-langkah backtesting ada di komentar header file.

**Catatan penting**: strategi ini single-symbol. Backtest bagus di satu
pair tidak berarti sistemnya jalan sebagai portofolio multi-coin. Untuk
itu tetap perlu backtest vectorized di notebook Python dengan universe
penuh.

## 3. Prompt Template

Template terstruktur untuk minta variasi strategi baru (trend filter
berbeda, exit logic berbeda, dll) dengan format yang konsisten dan
mengingatkan constraint anti-overfitting yang wajib disertakan setiap
kali minta strategi baru.

---

## Metodologi & keterbatasan yang perlu dipahami

- **Belum divalidasi out-of-sample.** Kode ini adalah implementasi logic,
  bukan bukti edge. Jalankan walk-forward dan OOS test sebelum menyimpulkan
  apa pun soal profitabilitas.
- **Friksi biaya belum termasuk di versi screener.** Fee taker, slippage,
  dan funding rate (kalau pakai futures) perlu ditambahkan sebelum menilai
  apakah sinyal ini profitable setelah cost.
- **Redundansi filter.** MA stack (SMA20>50>100) dan filter EMA100 mengukur
  hal yang mirip. Cek diagnostic output sebelum asumsikan keduanya
  independen memberi edge.
- **Sample size.** Jangan percaya metrik performa (Sharpe, profit factor)
  dari backtest dengan jumlah trade di bawah 100.

## Lisensi & kontribusi

Kode disediakan apa adanya untuk tujuan edukasi. Silakan fork, modifikasi,
dan uji sendiri. Kontribusi dan issue report dipersilakan.
