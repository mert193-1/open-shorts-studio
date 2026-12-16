# Open Shorts Studio — Türkçe hızlı başlangıç

Bu uygulamanın çekirdek işlevleri ücretsiz ve yereldir; uzun videoların uzak bir sunucuya yüklenmesi gerekmez.

1. Python 3.10+ ve FFmpeg/FFprobe kur. İkisini de PATH'e ekle.
2. ZIP'i aç ve `start_windows.bat` dosyasına çift tıkla.
3. Tarayıcıda http://127.0.0.1:8765 adresi açılır. Terminal açık kalmalıdır.
4. **Create Short:** Konu ve senaryo yaz veya örnek yükle. Stil seç; Voice Studio bölümünde sesleri dinle, konuşma hızını ayarla, altyazı ve marka tasarımını seç. Dilersen kendi görsel/videolarını, ses kaydını ve lisanslı fon müziğini ekle. Konuşma sırasında müzik seviyesi otomatik düşürülür. Render Short ile MP4 oluştur.
5. **Clip Finder:** Uzun videonu seç, varsa SRT altyazı yükle, hedef kesit uzunluğunu seç ve Find highlights butonuna bas. Önerilerden birini seç, başlangıç/bitişi düzelt, kadrajı seç ve Export vertical MP4 ile indir.
6. **My Library:** Önceki işlemler ve videolar burada görünür.

Önemli: Viral olma garantisi yoktur; puanlar görüntü/ses ve varsa metin sinyallerine göre tahmin değil, inceleme önerisidir. İngilizce yerel ses karakteri sentetik olabilir. Senaryo altyazıları yaklaşık zamanlanır. İsteğe bağlı Ollama / faster-whisper modelleri ayrıca kurulmalıdır; modeller paketle gelmez. Uygulama yalnızca yerel kullanım içindir ve dosyalar data klasörüne yazılır. PDFKutusu ile bağımsızdır.


## v0.2 ses ve görüntü seçenekleri

- Flite destekli FFmpeg sürümlerinde beş farklı klasik İngilizce ses.
- eSpeak kuruluysa İngilizce ve Türkçe ses; Windows'ta sistem anlatıcısı.
- İsteğe bağlı yerel Piper sinir ağı sesleri: sanal ortamda `python -m pip install piper-tts` çalıştır; uygun lisanslı `.onnx` ve eşleşen `.onnx.json` dosyalarını `data/voices/` altına yerleştir ve Voice Studio listesini yenile. Modeller paketle birlikte gelmez; sinir ağıyla üretim bu sürümde doğrulanmış değildir.
- Üç altyazı stili, giriş başlığı, isteğe bağlı marka, ses seviyesi düzenleme ve otomatik müzik kısma.
- Earth Rings belgesel görsel seti: özgün, yapay zekâ ile oluşturulan varsayımsal sahne görsellerinden kamera hareketleriyle üretilen kurgu; gerçek çekim değildir.
- Varsayılan sesler sentetiktir; yayınlamadan önce tüm görüntüleri, telaffuzu, altyazı zamanlarını ve kullanım haklarını kontrol et.
