"""Türkçe arayüz metinleri (tek merkezden yönetim için)."""

APP_TITLE = "BIST Teknik Analiz Paneli"
APP_SUBTITLE = "Eğitim amaçlıdır, yatırım tavsiyesi değildir"
HEADER_LAST_DATA = "Son veri"
HEADER_SOURCE = "Yahoo Finance · gecikmeli"

FOOTER_SOURCE = "Veri kaynağı: Yahoo Finance (gecikmeli, gerçek zamanlı değildir)."
FOOTER_GITHUB_LABEL = "GitHub'da kaynak kod"
GITHUB_URL = "https://github.com/mehmet-yuksell/Bist30"
FOOTER_KVKK = (
    "KVKK: Uygulama üyelik istemez ve kişisel veri toplamaz. Takip listen yalnızca bu tarayıcıda saklanır; "
    "hesaplama için oturum boyunca sunucuya iletilir, kalıcı olarak kaydedilmez. Barındırma hizmeti "
    "(Streamlit Community Cloud) standart teknik erişim kayıtları tutabilir."
)
FOOTER_CREDIT = "Mehmet Yüksel · 2026"

DISCLAIMER = (
    "Yatırım tavsiyesi değildir. Veriler Yahoo Finance üzerinden alınır ve "
    "gecikmeli olabilir. Eğitim amaçlı bir projedir."
)

ERROR_NETWORK = (
    "{ticker} için veri alınırken bir ağ hatası oluştu. Lütfen internet "
    "bağlantınızı kontrol edip tekrar deneyin."
)

ERROR_NO_DATA = (
    "{ticker} için seçilen tarih aralığında veri bulunamadı. Hisse kodunu "
    "veya tarih aralığını değiştirip tekrar deneyin."
)

ERROR_INCOMPLETE_DATA = (
    "{ticker} için veri eksik görünüyor. Lütfen daha sonra tekrar deneyin."
)

ERROR_NETWORK_BATCH = (
    "BIST 100 verileri alınırken bir ağ hatası oluştu. Lütfen internet "
    "bağlantınızı kontrol edip tekrar deneyin."
)

ERROR_NO_DATA_BATCH = "BIST 100 hisseleri için veri alınamadı."

ERROR_FX_UNAVAILABLE = (
    "USD/TL kuru verisi alınamadı. Lütfen tekrar deneyin veya TL görünümünü kullanın."
)

TAB_HISSE_DETAY = "Hisse Detay"
TAB_TARAMA = "BIST 100 Tarama"
TAB_KARSILASTIRMA = "Karşılaştırma"

EXPANDER_LABEL = "Bu ne anlama gelir?"
EXPLAIN_INDICATORS = "Göstergeler ne anlama gelir?"

EXPLANATIONS = {
    "sma_ema": (
        "SMA (Basit Hareketli Ortalama) ve EMA (Üssel Hareketli Ortalama), "
        "fiyatın belirli bir dönemdeki ortalamasını göstererek günlük "
        "dalgalanmaları yumuşatır. EMA, son fiyatlara daha fazla ağırlık "
        "verdiği için değişimlere SMA'dan daha hızlı tepki verir."
    ),
    "bollinger": (
        "Bollinger Bantları, fiyatın hareketli ortalaması etrafına, son "
        "dönemdeki oynaklığa (standart sapma) göre çizilen üst ve alt "
        "sınırlardır. Bantların daralması düşük oynaklığı, genişlemesi "
        "yüksek oynaklığı gösterir."
    ),
    "rsi": (
        "RSI (Göreceli Güç Endeksi), fiyat hareketinin hızını 0-100 "
        "arasında ölçer. Geleneksel olarak 70 üzeri 'aşırı alım', 30 altı "
        "'aşırı satım' bölgesi olarak yorumlanır. Tek başına bir sinyal "
        "değildir, diğer göstergelerle birlikte değerlendirilir."
    ),
    "macd": (
        "MACD, iki farklı hızdaki üssel hareketli ortalamanın (EMA) "
        "farkını gösterir. MACD çizgisinin kendi ortalaması olan sinyal "
        "çizgisinin üzerine çıkıp altına inmesi, momentumdaki değişimleri "
        "yansıtır."
    ),
    "golden_death_cross": (
        "Altın kesişim, kısa dönemli ortalamanın (50 günlük) uzun dönemli "
        "ortalamanın (200 günlük) üzerine çıkmasıdır; ölüm kesişimi ise "
        "tersidir. Bunlar gecikmeli göstergelerdir, her zaman doğru sonuç "
        "vermeyebilir."
    ),
    "normalized_return": (
        "Normalize edilmiş getiri, farklı fiyat seviyelerindeki hisselerin "
        "performansını adil şekilde karşılaştırabilmek için her hissenin "
        "başlangıç fiyatını 100 kabul ederek yeniden ölçeklendirir."
    ),
    "correlation": (
        "Korelasyon katsayısı, iki hissenin günlük getirilerinin birlikte "
        "hareket etme derecesini -1 ile +1 arasında ölçer. +1'e yakın "
        "değerler aynı yönde, -1'e yakın değerler ters yönde hareketi "
        "gösterir; 0'a yakın değerler aralarında belirgin bir doğrusal "
        "ilişki olmadığını gösterir. Geçmiş korelasyon, gelecekte aynı "
        "kalacağının garantisi değildir."
    ),
    "backtest": (
        "Sinyal Karnesi, seçtiğiniz hissede üç basit teknik sinyalin geçmişte "
        "nasıl performans gösterdiğini gösterir. Sinyal bir günün kapanışında "
        "oluşur, işlem ERTESİ GÜNÜN açılışında gerçekleştirilir (ileriye bakış "
        "hatası yoktur). Parametreler (RSI 14/30/70, MACD 12/26/9, SMA 50/200) "
        "sabittir; bu hisseye özel olarak optimize edilmemiştir."
    ),
    "bluetsman": (
        "Bluetsman v2, TradingView'deki iki Pine göstergesinin (Bluetsman-Alım ve Bluetsman-Sat) Python "
        "karşılığıdır; günlük vadede günlük, haftalık vadede haftalık mumlarla hesaplanır. Alım sinyali, EMA 13 "
        "EMA 34'ü yukarı kestiği mumda alım skoru en az 50 ise oluşur (70 ve üstü güçlü). Alım skoru (0-100) "
        "her mumda yedi bileşenden hesaplanır: Supertrend yukarı (20), ADX > 20 ve +DI baskın (15), RSI 50-65 "
        "(15, 75 üstünde yarıya iner), MACD histogramı (15), hacim ortalamanın 1-2 katı (15), 5 mumluk momentum "
        "(10) ve fiyatın EMA 34 üzerinde olması (10); MACD ve momentum ATR'ye bölünür. Satış sinyali EMA 5 EMA "
        "13'ü aşağı kestiği mumda oluşur; satış skoru yalnızca düşüş teyitlerinden hesaplanır (Supertrend aşağı, "
        "−DI baskın, RSI zayıflaması, düşen MACD, kırmızı mumda hacim, negatif momentum, fiyat EMA 13 altında). "
        "Skor 70 ve üstüyse SAT, 50-69 ise KAR AL. KAR AL pozisyonu kapatmaz (pozisyon başına bir kez); kapanış "
        "alış fiyatı − 2 × ATR(14) altına inerse STOP. Sinyaller pozisyon takibiyle üretilir: pozisyon açıkken "
        "yeni alım, pozisyon yokken satış sinyali çıkmaz. Fiyatlar TradingView gibi yalnızca bölünmeye göre "
        "düzeltilir (temettü düzeltmesi yok)."
    ),
    "usd_view": (
        "Türk Lirası yüksek enflasyon ve kur hareketleri nedeniyle zaman "
        "içinde değer kaybedebilir; bu da TL bazlı bir grafikte fiyatın "
        "'yükseliyor' görünmesine ama aslında dolar bazında aynı kaldığına "
        "ya da gerilediğine yol açabilir. Dolar bazında bakmak, kur "
        "etkisinden arındırılmış, uluslararası yatırımcıların gördüğüne "
        "daha yakın bir performans resmi verir."
    ),
}

BACKTEST_DISCLAIMER = (
    "Geçmiş performans gelecek için garanti değildir. Basitleştirilmiş bir "
    "modeldir; vergi, kayma (slippage) ve likidite dikkate alınmamıştır."
)

BACKTEST_INSUFFICIENT_SAMPLE = (
    "{name}: örnek sayısı yetersiz ({count} işlem), sonuç güvenilir değildir."
)

# ---------------------------------------------------------------------------
# Ortak arayüz durumları
# ---------------------------------------------------------------------------

LOADING_TEXT = "Veriler yükleniyor…"
ERROR_CARD_TITLE = "Veri şu anda alınamadı"
ERROR_CARD_HINT = "Sorun geçiciyse birkaç saniye sonra tekrar deneyebilirsiniz."
RETRY_LABEL = "Tekrar dene"

DATE_RANGE_LABEL = "Tarih aralığı"
DATE_RANGE_INCOMPLETE = "Lütfen bir başlangıç ve bitiş tarihi seçin."
DATE_RANGE_INVALID = "Başlangıç tarihi, bitiş tarihinden önce olmalıdır."

SYMBOL_PLACEHOLDER = "Örn. THYAO veya Türk Hava Yolları"
SYMBOL_HELP = "Listede Yahoo Finance'te güncel verisi bulunan {count} Borsa İstanbul hissesi yer alır."
SYMBOL_NOT_IN_LIST = "(listede yok)"

# ---------------------------------------------------------------------------
# Hisse Detay
# ---------------------------------------------------------------------------

HD_TICKER_LABEL = "Hisse (sembol veya şirket adıyla arayın)"
HD_EMPTY_TITLE = "Bir hisse seçin"
HD_EMPTY_BODY = (
    "Yukarıdaki kutuya sembol (örn. THYAO) veya şirket adı yazarak Borsa "
    "İstanbul'daki {count} hisse arasında arama yapabilirsiniz."
)
HD_VIEW_LABEL = "Grafik dönemi"
HD_VIEW_WINDOWS = {"1A": 30, "3A": 91, "6A": 182, "1Y": 365, "Tümü": None}
HD_CURRENCY_LABEL = "Para birimi"
HD_INDICATORS_LABEL = "Göstergeler"
HD_INDICATOR_BLUETSMAN = "Bluetsman"
HD_INDICATOR_OPTIONS = [HD_INDICATOR_BLUETSMAN, "EMA 5", "SMA 50", "SMA 200", "EMA 20", "Bollinger"]
HD_FX_ALIGN_FAILED = "USD/TL kuru bu tarih aralığı için hizalanamadı; TL görünümü kullanılıyor."

HERO_AS_OF = "{date} kapanışı · önceki kapanışa göre"
METRIC_52W_HIGH = "52 hafta en yüksek"
METRIC_52W_LOW = "52 hafta en düşük"
METRIC_PERIOD_HIGH = "Dönem en yüksek"
METRIC_PERIOD_LOW = "Dönem en düşük"
METRIC_VOLUME = "Hacim (adet)"
METRIC_RSI = "RSI (14)"

CHART_PANEL_VOLUME = "Hacim"
CHART_PANEL_RSI = "RSI (14)"
CHART_PANEL_MACD = "MACD (12, 26, 9)"
CHART_SERIES_SMA50 = "SMA 50"
CHART_SERIES_SMA200 = "SMA 200"
CHART_SERIES_EMA20 = "EMA 20"
CHART_SERIES_BL_FAST = "EMA 13"
CHART_SERIES_BL_SLOW = "EMA 34"
CHART_BL_SIGNAL = "Alım sinyali"
CHART_SERIES_BOLLINGER = "Bollinger (20, 2)"
CHART_SERIES_MACD = "MACD"
CHART_SERIES_SIGNAL = "Sinyal"
CHART_SERIES_HISTOGRAM = "Histogram"
CHART_PRICE_AXIS = "Fiyat ({currency})"

SUMMARY_TITLE = "Teknik Özet"
SUMMARY_CAPTION = "Göstergelerin mevcut durumunun tarafsız bir betimlemesidir."
SUMMARY_ROW_RSI = "RSI (14)"
SUMMARY_ROW_MACD = "MACD"
SUMMARY_ROW_PRICE_MA = "Fiyat ve ortalamalar"
SUMMARY_ROW_CROSS = "50 / 200 günlük"

BADGE_RSI_OVERBOUGHT = "Aşırı alım bölgesi"
BADGE_RSI_OVERSOLD = "Aşırı satım bölgesi"
BADGE_RSI_NEUTRAL = "Nötr bölge"
BADGE_MACD_CROSS_UP = "Pozitif kesişim"
BADGE_MACD_CROSS_DOWN = "Negatif kesişim"
BADGE_MACD_ABOVE = "Sinyalin üzerinde"
BADGE_MACD_BELOW = "Sinyalin altında"
BADGE_PRICE_ABOVE_BOTH = "İki ortalamanın üzerinde"
BADGE_PRICE_BELOW_BOTH = "İki ortalamanın altında"
BADGE_PRICE_MIXED = "Ortalamalar arasında"
BADGE_GOLDEN_CROSS = "Altın kesişim"
BADGE_DEATH_CROSS = "Ölüm kesişimi"
BADGE_SMA_ABOVE = "50, 200'ün üzerinde"
BADGE_SMA_BELOW = "50, 200'ün altında"
BADGE_INSUFFICIENT = "Yetersiz veri"

# Güncellik ve piyasa durumu
LIVE_LAST_DATA = "Son veri"
LIVE_UPDATED = "Son güncelleme"
LIVE_MARKET = "Piyasa"
LIVE_OPEN = "Açık"
LIVE_CLOSED = "Kapalı"
LIVE_REFRESH = "Şimdi yenile"
LIVE_REFRESH_WAIT = "Veri en fazla 2 dakikada bir yenilenebilir. {seconds} sn sonra tekrar deneyin."
LIVE_STALE = "Veri güncellenemedi, {minutes} dakika önceki veri gösteriliyor."
LIVE_HISTORY_MISSING = (
    "{count} hissenin 2000'den bu yana geçmişi şu an Yahoo'dan inmedi; bu hisselerde satış skoru TradingView'dekinden "
    "farklı olabilir. 10 dakika sonra yeniden denenir."
)
LIVE_LOADING = "Fiyatlar indiriliyor… Günün ilk açılışında 2000'den bu yana geçmiş de iner (yaklaşık 1 dakika)."
LIVE_SESSION_NOTE = "Bugünkü mum henüz kapanmadı. Sinyaller 18:10 kapanışında kesinleşir."
LIVE_SETTLING_NOTE = (
    "Seans kapandı; Yahoo verisi ~15 dakika gecikmeli olduğu için bugünkü sinyaller "
    "18:40'tan sonraki güncellemeyle kesinleşir."
)

# ---------------------------------------------------------------------------
# Sinyal Karnesi
# ---------------------------------------------------------------------------

BT_EXPANDER = "Sinyal Karnesi: RSI, MACD ve SMA sinyallerinin geçmiş performansı"
BT_CAPTION = (
    "Seçtiğiniz hissede üç basit teknik sinyalin geçmiş performansı. "
    "Sinyal gün sonunda oluşur, işlem ertesi günün açılışında gerçekleşir."
)
BT_COST_LABEL = "İşlem maliyeti (%, her yönde)"
BT_COST_HELP = "Alış ve satışta ayrı ayrı uygulanan varsayımsal komisyon/maliyet."
BT_NEED_MORE_DATA = (
    "Sinyal Karnesi için en az ~210 günlük veri gerekir (200 günlük ortalama "
    "hesaplanabilsin diye). Lütfen tarih aralığını genişletin."
)
BT_TOTAL_RETURN = "Toplam getiri"
BT_MAX_DRAWDOWN = "Maks. düşüş"
BT_NUM_TRADES = "İşlem sayısı"
BT_WIN_RATE = "Kazanç oranı"
BT_TAG_BEST = "En yüksek getiri"
BT_TAG_WORST = "En düşük getiri"
BT_TAG_BENCHMARK = "Karşılaştırma ölçütü"
BT_SAMPLE_TITLE = "Örnek sayısı yetersiz"
BT_EQUITY_TITLE = "Getiri Eğrileri Karşılaştırması"
BT_TRADES_TITLE = "İşlem Noktaları"
BT_TRADES_PICK = "Hangi stratejinin işlem noktalarını görmek istersiniz?"
BT_ENTRY = "Giriş"
BT_EXIT = "Çıkış"

# ---------------------------------------------------------------------------
# BIST 100 Tarama
# ---------------------------------------------------------------------------

TS_PROVISIONAL_BADGE = "Ön sinyal"
TS_SIGNAL_PRICE = "Sinyal fiyatı"
TS_SINCE = "sinyalden bu yana"
TS_RSI = "RSI"
TS_VOLUME = "Hacim"
TS_VOLUME_VALUE = "{ratio}×"

TR_RISING = "Yükselen"
TR_FALLING = "Düşen"
TR_SIGNAL_TODAY_SUB = "ön sinyal"
TR_AS_OF = "{date} itibarıyla · günlük değişim önceki kapanışa göre"
TR_LIST_TITLE = "BIST 100 Hisseleri"
TR_FILTER_LABEL = "Göster"
TR_FILTER_ALL = "Tümü"
TR_SEARCH_LABEL = "Hisse kodu veya şirket adı ara"
TR_SEARCH_PLACEHOLDER = "Örn. GARAN veya Koç"
TR_SORT_LABEL = "Sırala"
TR_SORT_OPTIONS = {
    "score_desc": "Alım skoru (yüksekten)",
    "change_desc": "Değişim (yüksekten)",
    "change_asc": "Değişim (düşükten)",
    "ticker": "Hisse (A-Z)",
}
TR_MISSING = "{count} hisse için veri alınamadı ve listeden çıkarıldı."
TR_NO_RESULTS = "Filtrelere uyan hisse yok. Arama metnini değiştirin."
TR_NO_DATA = "Hiçbir hisse için veri alınamadı."
TR_COL_TICKER = "Hisse"
TR_COL_COMPANY = "Şirket"
TR_COL_PRICE = "Son Fiyat"
TR_COL_CHANGE = "Günlük Değişim"
TR_COL_RSI = "RSI"
TR_COL_VOLUME = "Hacim x"
TR_STRIP_FLAT = "{count} değişmeyen"
TR_STRIP_OF = "{count} hisse içinde"

# ---------------------------------------------------------------------------
# Karşılaştırma
# ---------------------------------------------------------------------------

KR_TICKERS_LABEL = "Hisseler (sembol veya şirket adıyla arayın)"
KR_LIMIT_HINT = "{count}/5 hisse seçili · en az 2, en fazla 5 hisse karşılaştırılabilir."
KR_NEED_TWO_TITLE = "En az 2 hisse seçin"
KR_NEED_TWO = "Karşılaştırma için yukarıdaki kutudan 2 ile 5 arasında hisse seçin."
KR_NOT_ENOUGH = "Karşılaştırma için yeterli veri alınamadı."
KR_RANK_TITLE = "Dönem Getirisi Sıralaması"
KR_RETURN_TITLE = "Normalize Edilmiş Getiri (Başlangıç = 100)"
KR_CORR_TITLE = "Korelasyon Isı Haritası"
KR_CORR_NOT_ENOUGH = "Korelasyon hesaplamak için yeterli ortak veri yok."
KR_PERIOD = "{start} – {end}"

DATE_BUTTON_LABEL = "Tarih"
BT_PRICE_LEGEND = "Fiyat (düzeltilmiş, TL)"

# ---------------------------------------------------------------------------
# Takip Listem
# ---------------------------------------------------------------------------

TAB_TAKIP = "Takip Listem"
TK_TITLE = "⭐ Takip Listem"
TK_CAPTION = (
    "Takip ettiğin hisseler iki vade için tek tabloda. Liste yalnızca bu tarayıcıda saklanır "
    "(başka cihaz için JSON indir/yükle). Eğitim amaçlıdır, yatırım tavsiyesi değildir."
)
TK_LOADING = "Liste tarayıcıdan yükleniyor…"
TK_ADD_TITLE = "Hisse ekle"
TK_ADD_CODE = "Hisse (listeden seç ya da kodu yaz; BIST 100 dışı da olur)"
TK_ADD_PRICE = "Alış fiyatı (isteğe bağlı)"
TK_ADD_QTY = "Adet (isteğe bağlı)"
TK_ADD_NOTE = "Not (isteğe bağlı)"
TK_ADD_BUTTON = "Ekle / güncelle"
TK_ADD_HELP = "Alış fiyatı girilen hisse \"elimde var\" sayılır; kâr/zarar ve satış kararları buna göre hesaplanır."
TK_BAD_CODE = "Geçersiz hisse kodu. 2-6 harf/rakam olmalı (örn. THYAO)."
TK_NOT_FOUND = "{kod} için Yahoo Finance'te veri bulunamadı; listeye eklenmedi."
TK_ADDED = "{kod} listeye eklendi."
TK_EMPTY = "Takip listen boş. Yukarıdan hisse ekleyebilirsin."
TK_SUMMARY_TITLE = "Karar özeti"
TK_SUMMARY_NONE = "Şu an karar özetine giren bir durum yok."
TK_TABLE_TITLE = "Liste"
TK_NO_DATA = "veri yok"
TK_HELD = "Elimde"
TK_COL_CODE = "Hisse"
TK_COL_PRICE = "Fiyat"
TK_COL_CHANGE = "Değişim"
TK_COL_PL_PCT = "K/Z %"
TK_COL_PL_TL = "K/Z TL"
TK_COL_SIGNAL = "{v} son sinyal"
TK_COL_NOTE = "Not"
TK_SIGNAL_BUY = "Alım"
TK_EDIT_TITLE = "Listeyi düzenle"
TK_EDIT_DELETE = "Sil"
TK_EDIT_SAVE = "Değişiklikleri kaydet"
TK_EDIT_SAVED = "Liste güncellendi."
TK_BACKUP_TITLE = "Yedekle / taşı"
TK_DOWNLOAD = "Listeyi indir (JSON)"
TK_UPLOAD = "Listeyi yükle (JSON)"
TK_UPLOAD_APPLY = "Yüklenen listeyi kullan (mevcut listenin yerine geçer)"
TK_UPLOAD_OK = "{n} hisselik liste yüklendi."
TK_UPLOAD_BAD = "Liste yüklenemedi: {hata}"

# ---------------------------------------------------------------------------
# Bluetsman v2 (bluetsman.py, pine/ klasöründeki TradingView Pine kodlarının karşılığı)
# ---------------------------------------------------------------------------

VADE_LABEL = "Vade"
VADE_OPTIONS = {"kisa": "Günlük", "orta": "Haftalık"}
VADE_SHORT = {"kisa": "Günlük", "orta": "Haftalık"}
VADE_WEEK_NOTE = "Bu haftanın mumu cuma kapanışına kadar kesinleşmez; bu haftanın sinyalleri ön sinyaldir."
VADE_ONCE = {"kisa": "{days} gün önce", "orta": "{days} hafta önce"}
VADE_BUGUN = {"kisa": "Bugün", "orta": "Bu hafta"}

AL_TITLE = {"kisa": "Bugünün Alım Sinyalleri", "orta": "Bu Haftanın Alım Sinyalleri"}
AL_CAPTION = (
    "Bluetsman v2: son mumda EMA 13 EMA 34'ü yukarı kesti ve alım skoru en az 50 (70+ güçlü). Pozisyonu "
    "açık hisselerde yeni alım sinyali çıkmaz. Skora göre sıralı."
)
AL_NONE = {"kisa": "Bugün alım sinyali yok", "orta": "Bu hafta alım sinyali yok"}

ST_TITLE = {"kisa": "Bugünün Satış Sinyalleri", "orta": "Bu Haftanın Satış Sinyalleri"}
ST_CAPTION = (
    "Bluetsman v2: açık pozisyonda EMA 5 EMA 13'ü aşağı kesti (satış skoru 70+ SAT, 50-69 KAR AL) ya da "
    "kapanış stop seviyesinin (alış − 2 × ATR) altına indi (STOP)."
)
ST_NONE = {"kisa": "Bugün satış sinyali yok", "orta": "Bu hafta satış sinyali yok"}
ST_RECENT_TITLE = {"kisa": "Son 5 günün satış sinyalleri", "orta": "Son 5 haftanın satış sinyalleri"}
ST_RECENT_META = "{when} · skor {score} · sinyal fiyatı {price}"

KF_TITLE = "Kısa Vade Fırsatları"
KF_CAPTION = {
    "kisa": "Son 5 günde alım sinyali gelen ve pozisyonu hâlâ açık (SAT ya da STOP gelmemiş) hisseler.",
    "orta": "Son 5 haftada alım sinyali gelen ve pozisyonu hâlâ açık (SAT ya da STOP gelmemiş) hisseler.",
}
KF_NONE = {
    "kisa": "Son 5 günde pozisyonu hâlâ açık alım sinyali yok.",
    "orta": "Son 5 haftada pozisyonu hâlâ açık alım sinyali yok.",
}

TT_TITLE = {False: "Yarın Sinyal Verebilir", True: "Bugün Kapanışta Sinyal Verebilir"}
TT_CAPTION = (
    "Alım sinyaline bir mum kalan hisseler: gösterilen fiyatın üstünde kapanır ve hacim 20 günlük ortalamanın "
    "gösterilen katını geçerse EMA 13 EMA 34'ü keser ve alım skoru 50'yi aşar. Fiyat, kesişim için gereken "
    "kapanıştan hesaplanır; pozisyonu açık hisseler dahil değildir. Sinyale en yakın olan önce."
)
TT_NONE = {False: "Yarın sinyal verebilecek hisse yok (gereken kapanış %5'ten uzak ya da skor yetmiyor)",
           True: "Bugün kapanışta sinyal verebilecek hisse yok"}
TT_BADGE = "Sinyale 1 mum"
TT_MISSING_TITLE = "Kesişime yakın ama alım skoru 50'nin biraz altında (etiketler puanı zayıf kalan bileşenler)"
TT_MISSING_META = "kesişim için kapanış ≥ {price} ({pct}) · o fiyatta skor {score}"
TT_HISTORY = (
    "Liste, ertesi günün hacmini ortalamanın 1,05 katı varsayarak hesaplanır; gerçek hacim ve fiyat farklı "
    "gelirse sinyal oluşmayabilir. Gereken fiyattan alım emri vermek için tek başına yeterli değildir."
)
IG_TITLE = {False: "2 Gün Sonra Sinyal Verebilir", True: "Yarın Kapanışta Sinyal Verebilir"}
IG_CAPTION = (
    "Alım sinyaline iki mum kalan hisseler (izleme listesi): iki gün art arda yükselirse ikinci günün "
    "kapanışında EMA 13 EMA 34'ü keser ve alım skoru 50'yi aşar. Ertesi akşam durum sürüyorsa hisse kesin "
    "fiyatla bir üstteki listeye geçer."
)
IG_NONE = "Sinyale iki mum kalan hisse yok"
IG_BADGE = "Sinyale 2 mum"
IG_META = "2. gün kapanış ≥ {price} ({pct}) · günde ≈ {daily} yükseliş · beklenen skor {score}"
IG_HISTORY = (
    "İki günlük yükseliş varsayımına dayanır; listedeki hisselerin çoğu iki gün sonra sinyal vermez. Alım "
    "yeri değil, yarının listesini erken görmek içindir."
)
TT_PRICE = "Gereken kapanış"
TT_PRICE_VALUE = "≥ {price}"
TT_DISTANCE = "Şu anki fiyattan"
TT_VOLUME = "Gereken hacim"
TT_VOLUME_VALUE = "ortalamanın ≥ {ratio}×"
TT_SCORE = "Beklenen skor"
BL_TRIGGER = {False: "Yarın sinyal için: kapanış ≥ {price} ({pct}) ve hacim ortalamanın ≥ {ratio}×.",
              True: "Bugün kapanışta sinyal için: kapanış ≥ {price} (şu andan {pct}) ve hacim ortalamanın ≥ {ratio}×."}
BL_TRIGGER_MISSING = (
    "Kesişim için kapanış ≥ {price} ({pct}) yeterli ama o fiyatta alım skoru {score} (50 gerekir); "
    "zayıf kalan: {missing}."
)
BL_TRIGGER_TWO = {False: "Sinyale 2 mum: 2 gün sonra kapanış ≥ {price} ({pct}, günde ≈ {daily} yükselişle).",
                  True: "Sinyale 2 mum: yarın kapanış ≥ {price} (şu andan {pct}, günde ≈ {daily} yükselişle)."}
DA_TITLE = "Düşükte ve Sağlam Adaylar"
DA_CAPTION = (
    "Son 20 günün zirvesinden en az %3 aşağıda, bugün sıçramamış hisselerden en sakin ve yıllık zirvesine en yakın "
    "5 tanesi; Bluetsman alım skoru da sıralamaya katılır. EMA kesişimi beklenmez, gelirse teyit sayılır. Büyük "
    "düşüş riski daha az olanı seçer; yükseleceği anlamına gelmez."
)
DA_NONE = "Bugün koşulları sağlayan hisse yok"
DA_RISK = "10 günde %10+ düşme"
DA_RISK_BADGE = "Risk {pct}"
DA_RISK_VALUE = "{pct} · {grup}"
DA_FROM_HIGH = "20 gün zirvesinden"
DA_SCORE = "Bluetsman alım skoru"
DA_CONFIRM = "Teyit"
DA_CONFIRM_OPEN = "alım sinyali var ({when})"
DA_CONFIRM_NEAR = "kesişime {pct}"
DA_CONFIRM_OLD = "eski alım sürüyor"
DA_CONFIRM_WAIT = "henüz yok"
DA_HISTORY = (
    "Geçmişte her 100 adaydan {arti} tanesi 10 işlem günü sonra artıda kapandı, {kayip} tanesi %10'dan fazla düştü; "
    "aynı günlerde rastgele 100 hissede {r_arti} ve {r_kayip} (2015-2026, {n} seçim, maliyet düşülmüş). Fark "
    "kazançta değil, büyük kaybın azlığında."
)
RISK_GROUP = {"dusuk": "düşük", "orta": "orta", "yuksek": "yüksek", "cok_yuksek": "çok yüksek"}
RISK_TITLE = "Düşüş Riski"
RISK_CAPTION = "Güncel fiyat, oynaklık ve hacimle hesaplanan tahmin; veri her yenilendiğinde değişir."
RISK_LABEL = "10 işlem gününde %10+ düşme ihtimali"
RISK_GROUP_LABEL = "Risk düzeyi"
RISK_NOTE = (
    "Benzer durumdaki hisselerin geçmişte ne sıklıkta %10'dan fazla düştüğünü gösterir (2018-2026). Yön tahmini "
    "değildir: düşük riskli hisse de düşebilir, haber ve bilanço etkisini bilmez."
)
KN_TITLE = "Canlı Karne"
KN_CAPTION = (
    "Yukarıdaki adaylar her akşam kapanıştan sonra kaydedilir ve sonradan değiştirilmez. Kuralın gerçekten işe "
    "yarayıp yaramadığı burada görülür."
)
KN_EMPTY = "Henüz kayıt yok"
KN_EMPTY_BODY = "İlk adaylar kapanıştan sonraki akşam kaydında buraya eklenir; ilk sonuçlar 10 işlem günü sonra görünür."
KN_ERROR = "Karne kayıtlarına şu an ulaşılamıyor; panelin geri kalanı etkilenmez."
KN_WAITING = "{date} tarihinden beri {n} aday kaydedildi; hiçbiri henüz 10 işlem gününü doldurmadı."
KN_COUNT = "Sonuçlanan aday"
KN_COUNT_SUB = "{gun} işlem günü"
KN_UP = "Artıda kapanan"
KN_LOSS = "%10'dan fazla düşen"
KN_AVG = "Ortalama sonuç"
KN_MARKET_SUB = "BIST 100: {value}"
KN_FEW = "Sonuç sayısı az ({n}); en az {min} aday sonuçlanmadan bu oranlara güvenmeyin."
KN_LAST = "Son kaydedilen adaylar"
KN_META_OPEN = "{date} · {price} · düşme riski {risk} · {gun}. gün"
KN_META_DONE = "{date} · {price} · düşme riski {risk} · 10 gün sonucu {sonuc}"
KN_EXIT = "Çıkış uyarısı: {ad}"
KN_NOTE = (
    "Yüzdeler aday günü kapanışından bugüne. Çıkış uyarısı, Satım göstergesinin STOP ve SAT kurallarının aday günü "
    "alınmış gibi uygulanmasıdır; 10 günlük sonuç çıkış uyarısını hesaba katmaz."
)
SIGNAL_ADX = "ADX"
SIGNAL_SELL_SCORE = "Satış skoru"
SIGNAL_SELL_SCORE_VALUE = "{score} / 100"

TR_COL_RISK = "Düşme riski"
TR_COL_SCORE = "{v} skor"
TR_TABLE_HINT = "Bir satıra tıklayınca o hisse Hisse Detay sekmesinde açılır."
TR_COL_BUY = "{v} alım"
TR_COL_SELL = "{v} satış"
TR_SIGNAL_TODAY = {"kisa": "Bugün alım sinyali", "orta": "Bu hafta alım sinyali"}
TR_SELL_TODAY = {"kisa": "Bugün satış sinyali", "orta": "Bu hafta satış sinyali"}
TR_FILTER_SIGNAL = {"kisa": "Son {days} günde sinyal verenler", "orta": "Son {days} haftada sinyal verenler"}
TR_NO_SIGNALS = {
    "kisa": "Son {days} işlem gününde hiçbir BIST 100 hissesinde alım ya da satış sinyali oluşmadı.",
    "orta": "Son {days} haftada hiçbir BIST 100 hissesinde alım ya da satış sinyali oluşmadı.",
}
TR_LIST_CAPTION = (
    "Skor: Bluetsman v2 alım skoru (0-100, her mumda hesaplanır). Alım ve satış sütunları son 10 mumdaki en "
    "yeni sinyaldir. Bileşen bileşen ayrıntı Hisse Detay sekmesinde."
)
TR_LIST_META_VADE = "Günlük {k} · Haftalık {o} · RSI {rsi}"

BL_TITLE = "Bluetsman v2"
BL_CAPTION = {
    "kisa": "TradingView'deki Bluetsman-Alım ve Bluetsman-Sat göstergelerinin karşılığı; günlük mumlar, bölünmeye göre düzeltilmiş fiyat.",
    "orta": "TradingView'deki Bluetsman-Alım ve Bluetsman-Sat göstergelerinin karşılığı; haftalık mumlar, bölünmeye göre düzeltilmiş fiyat.",
}
BL_STATUS_TODAY = {"kisa": "Bugün alım sinyali (skor {score})", "orta": "Bu hafta alım sinyali (skor {score})"}
BL_STATUS_TODAY_PROVISIONAL = "Ön alım sinyali (skor {score}) · mum kapanınca kesinleşir"
BL_STATUS_RECENT = "Son alım sinyali {when} ({date}, skor {score})"
BL_STATUS_NONE = {"kisa": "Son {days} işlem gününde alım sinyali yok", "orta": "Son {days} haftada alım sinyali yok"}
BL_STATUS_NO_DATA = "Göstergeler için yeterli veri yok (en az 60 gün ya da 40 hafta); tarih aralığını genişletin."
BL_MET = "Sinyal: EMA 13 EMA 34'ü yukarı kestiği mumda alım skoru en az 50 (70 ve üstü güçlü)."
BL_POSITION_OPEN = "Pozisyon açık: alış {price} ({when}) · stop {stop} · K/Z {pl}"
BL_POSITION_OPEN_KAR_AL = "Pozisyon açık, KAR AL alındı: alış {price} ({when}) · stop {stop} · K/Z {pl}"
BL_POSITION_NONE = "Pozisyon boşta."
BL_SCORE_LABEL = "Alım skoru (0-100)"
BL_ITEM_LABELS = {
    "trend": "Supertrend yukarı",
    "adx": "ADX > 20, +DI baskın",
    "rsi": "RSI 50-65",
    "macd": "MACD histogramı",
    "volume": "Hacim (ort. 1-2×)",
    "momentum": "Momentum (5 mum)",
    "price": "Fiyat > EMA 34",
}
ST_CARD_TITLE = "Satış skoru"
ST_STATUS_TODAY = {"kisa": "Bugün {ad} sinyali (skor {score})", "orta": "Bu hafta {ad} sinyali (skor {score})"}
ST_STATUS_RECENT = "Son satış sinyali: {ad}, {when} ({date}, skor {score})"
ST_STATUS_NONE = {"kisa": "Son {days} işlem gününde satış sinyali yok", "orta": "Son {days} haftada satış sinyali yok"}
ST_RULE = (
    "Satış sinyali: açık pozisyonda EMA 5 EMA 13'ü aşağı keser; satış skoru 70+ SAT, 50-69 KAR AL (pozisyonu "
    "kapatmaz, pozisyon başına bir kez). Kapanış alış − 2 × ATR(14) altına inerse STOP. Puanlar bugünkü değerlerdir."
)
ST_SCORE_LABEL = "Satış skoru (0-100)"
ST_ITEM_LABELS = {
    "trend": "Supertrend aşağı",
    "adx": "ADX > 20, −DI baskın",
    "rsi": "RSI zayıflıyor",
    "macd": "MACD histogramı düşüyor",
    "volume": "Kırmızı mumda hacim",
    "momentum": "Negatif momentum",
    "price": "Fiyat < EMA 13",
}
BL_HISTORY_TITLE = "Geçmiş sinyaller (seçili tarih aralığı)"
BL_HISTORY_SUMMARY = "{alim} alım · {kar_al} KAR AL · {sat} SAT · {stop} STOP sinyali"
BL_HISTORY_EMPTY = "Seçili tarih aralığında hiç sinyal oluşmadı."
BL_HISTORY_CAPTION = {
    "kisa": "{n} gün sonra: sinyal günü kapanışından {n} işlem günü sonraki kapanışa değişim.",
    "orta": "{n} hafta sonra: sinyal haftası kapanışından {n} hafta sonraki kapanışa değişim.",
}
BL_COL_DATE = "Tarih"
BL_COL_KIND = "Sinyal"
BL_COL_SCORE = "Skor"
BL_COL_CLOSE = "Kapanış"
BL_COL_FORWARD = {"kisa": "{n} gün sonra", "orta": "{n} hafta sonra"}
BL_KIND_LABELS = {"alim": "Alım", "kar_al": "KAR AL", "sat": "SAT", "stop": "STOP"}

CHART_SERIES_BL_SELL = "EMA 5"
CHART_KAR_AL = "KAR AL"
CHART_SAT = "SAT"
CHART_STOP = "STOP"
HD_INDICATOR_EMA5 = "EMA 5"
HD_WEEKLY_INDICATORS = "Haftalık vadede mumlar ve göstergeler haftalıktır (SMA 50 = 50 hafta)."
KR_WEEKLY_NOTE = "Haftalık vadede getiri ve korelasyon haftalık kapanışlarla hesaplanır."

TK_SUMMARY_CAPTION = (
    "Yalnızca Bluetsman v2 alım, satış ve STOP sinyallerine dayalı hatırlatmadır (son 5 mum, iki vade)."
)
TK_COL_SCORE = "{v} skor"
