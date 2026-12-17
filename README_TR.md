# Open Shorts Studio — Türkçe hızlı başlangıç

Her konuya ve içerik üreticisine açık, yerel çalışan dikey video stüdyosu. Hazır örnek proje, kanal adı, konuya özel görsel veya müzik içermez.

## Windows
1. ZIP'i yazılabilir bir klasöre çıkar.
2. **setup_windows.bat** dosyasına çift tıkla, kurulum istemlerini oku ve onayla. Eksik Python ve FFmpeg varsa WinGet ile kurmayı teklif eder; ayrıca isteğe bağlı ses/yüz/konuşma tanıma motorları yüklenebilir.
3. Sonraki kullanımlarda **start_windows.bat**. Tarayıcı adresi http://127.0.0.1:8765. Terminali açık bırak.
4. Windows üzerinde gerçek cihaz testi henüz yapılmadı; WinGet yoksa Python 3.10+ ve FFmpeg/FFprobe'u elle kurup PATH'e ekle.

## Kullanım
- **Create Short:** kendi başlığını ve metnini yaz. Düz renk arka plan seç veya medyanı yükle. Sahne zaman çizelgesinde sıralama, görüntü, video başlangıcı, kadraj ve sessiz süreyi belirle.
- **Voice Studio:** mevcut sesleri dinle, ara, konuşma hızını ayarla. Kendi ses kaydını veya izinli fon müziğini yükleyebilirsin. Klasik yerel sesler sentetiktir.
- **Clip Finder:** uzun video yükle; denge, konuşma veya görsel hareket modunu seç. Varsa SRT veya yerel Whisper modeli ekle. Gerçek video karelerini, göreceli etkinlik grafiğini ve kesit aralıklarını incele. 540×960 taslak ön izlemesi al; istersen en fazla 12 kesiti (toplam 10 dakika) kuyruğa ekleyip ayrı MP4/SRT ve manifest içeren ZIP olarak dışa aktar. Öneri puanı izlenme tahmini değildir.
- **Projects:** ilk kez isim verip kaydet, sonraki düzenlemeler otomatik kaydedilir. Sahneler, ses ayarları, medya referansları, klip analizi ve kuyruk tekrar açılabilir. Eski sekmelerin daha yeni kayıtları ezmesi engellenir. Kaydedilen proje aynı bilgisayardaki veri klasörüne bağlıdır; taşımak/yedeklemek için tüm `data/` klasörünü koru.
- **Jobs:** bekleyen veya çalışan işlemleri iptal et. Bazı yapay zekâ işlemleri güvenli kontrol noktasına ulaşınca durur.
- **Publishing kit:** kendi metninden başlık, açıklama ve kapak üret; düzenleyip indir. Kapak düz renk veya kendi bitmiş video karesinden oluşturulur.

## İsteğe bağlı gelişmiş motorlar

Sanal ortamda `python -m pip install -r requirements-ai.txt` ile kurulabilir.
- **Piper:** lisansı uygun `.onnx` ve `.onnx.json` çifti `data/voices/` içine. Ses listesinde filtre ve yenileme; çok konuşmacılı modellerde ayrı sesler.
- **Whisper:** yerel model dizinini seçersen konuşma tanımaya dayalı kelime zamanları kullanılabilir. Model yoksa animasyonlu altyazı yaklaşık zamanlanır.
- **OpenCV:** yerel yüz algılama ile hareketli dikey kadraj. Yüz algılanmazsa merkez kadraj; konuşan kişiyi kesin belirleyemez.

Modeller dahil değildir, uçtan uca sinir ağı/yüz algılama testleri bu ortamda çalıştırılamadı. Hareketli kadraj kodlama testi kontrollü koordinatlarla başarılı. Her klip önerisini, sesi, altyazıyı, kadrajı ve ticari kullanım haklarını kontrol et. Viral olma garantisi yoktur. Medyan uzak sunucuya gönderilmez.
