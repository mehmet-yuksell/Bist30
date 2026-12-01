# Bluetsman v2 — TradingView Pine Script göstergeleri

Bu klasördeki iki dosya, Bluetsman Alım 1.2 ve Satım 1.2 göstergelerinin yeniden yazılmış
**v2 sürümüdür**. Panel (`bluetsman.py`) bu iki göstergenin varsayılan ayarlarla Python karşılığını
çalıştırır; TradingView'da da varsayılan ayarlarla kullanırsan aynı sinyalleri görürsün.

| Dosya | Gösterge |
|---|---|
| `bluetsman-alim-v2.pine` | Bluetsman-Alım: EMA 13/34 yukarı kesişimi + 0–100 alım skoru |
| `bluetsman-sat-v2.pine` | Bluetsman-Sat: EMA 5/13 aşağı kesişimi + 0–100 satış skoru, KÂR AL / SAT / STOP |

**Durum:** Python karşılığı birim testleriyle doğrulandı; Pine kodları TradingView derleyicisinde
henüz derlenmedi.

## v2'de 1.2'ye göre değişenler

- Supertrend ve ADX hazır fonksiyonlarla (`ta.supertrend`, `ta.dmi`); ADX'te +DI/−DI yönü kontrol edilir.
- Sinyal = EMA kesişimi (tetikleyici) + skor ≥ minimum (varsayılan 50); 70+ güçlü sinyal.
- MACD ve momentum ATR'ye bölünür (ucuz ve pahalı hissede aynı ölçek); hacim 1.0x–2.0x kademeli.
- Satış skoru yalnız düşüş teyitlerine puan verir; skorların toplam maksimumu tam 100.
- Repaint koruması (yalnız kapanmış mum), alarmlar, bilgi tablosu.
- Pozisyon takibi: iki script aynı durum makinesiyle "pozisyonda mıyım" hesaplar.
- Sat: ATR'ye dayalı STOP sinyali ve kesikli stop çizgisi; KÂR AL modu "Tamamını sat" / "Kısmi sat".

## TradingView'a yükleme

1. TradingView'da grafiği aç → alttaki **Pine Editor**.
2. Dosyanın tüm içeriğini yapıştır → **Kaydet** → **Grafiğe ekle**.
3. İkinci dosya için aynısını yeni bir script olarak yap.

İki script'in pozisyon durumu aynı kalsın diye, birinde değiştirdiğin ayarı diğerinin
"Alım Senkronu" / "Satış Senkronu" grubunda da aynı yap.
