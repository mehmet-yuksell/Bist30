"""Günün adaylarını karne dosyasına ekler (her akşam GitHub Actions çalıştırır; elle de çalışır).

    python tools/aday_kaydet.py aday_karnesi.csv

Seans sürerken ya da kapanış verisi oturmadan kayıt yapılmaz. Gün zaten kayıtlıysa dosya değişmez.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import karne
import market
import panel_veri as pv
import tahmin
from config import BIST100_TICKERS
from data import get_multiple_price_histories

MIN_HISSE = 90      # daha az hissenin son günü geldiyse sıralama eksik olur: kayıt yapılmaz
PARCA = 25


def main(yol: Path) -> int:
    kodlar = tuple(BIST100_TICKERS)
    ham = {}
    for i in range(0, len(kodlar), PARCA):
        ham.update(get_multiple_price_histories.__wrapped__(kodlar[i:i + PARCA]))
    sonuclar = {kod: s for kod, df in ham.items() if (s := pv.analiz(df, pv.KISA)) is not None}
    t = tahmin.tablo(sonuclar)
    if len(t) < MIN_HISSE:
        print(f"Yalnızca {len(t)} hissenin son günü var (en az {MIN_HISSE}); kayıt yapılmadı.")
        return 1
    tarih = t.attrs["tarih"]
    if market.provisional(market.now(), tarih.date()):
        print(f"{tarih:%Y-%m-%d} kapanışı henüz kesin değil; kayıt yapılmadı.")
        return 1
    kayit = karne.oku(yol.read_text(encoding="utf-8")) if yol.exists() else karne.bos()
    yeni = karne.ekle(kayit, karne.gun_kaydi(t))
    if len(yeni) == len(kayit):
        print(f"{tarih:%Y-%m-%d} zaten kayıtlı ya da aday yok.")
        return 0
    yol.write_text(karne.yaz(yeni), encoding="utf-8", newline="\n")
    print(yeni[yeni["tarih"] == tarih].to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows konsolunda Türkçe harfler
    raise SystemExit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "aday_karnesi.csv")))
