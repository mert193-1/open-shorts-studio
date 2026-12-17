# Open Shorts Studio — Türkçe hızlı başlangıç

Her konuya ve içerik üreticisine açık, yerel çalışan dikey video stüdyosu. Hazır örnek proje, kanal adı, konuya özel görsel veya müzik içermez.

## Windows
1. ZIP'i yazılabilir bir klasöre çıkar.
2. **setup_windows.bat** dosyasına çift tıkla, kurulum istemlerini oku ve onayla. Eksik Python ve FFmpeg varsa WinGet ile kurmayı teklif eder; ayrıca isteğe bağlı ses/yüz/konuşma tanıma motorları yüklenebilir.
3. Sonraki kullanımlarda **start_windows.bat**. Tarayıcı adresi http://127.0.0.1:8765. Terminali açık bırak.
4. Windows üzerinde gerçek cihaz testi henüz yapılmadı; WinGet yoksa Python 3.10+ ve FFmpeg/FFprobe'u elle kurup PATH'e ekle.

## Kullanım
- **Create Short:** kendi başlığını ve metnini yaz. Düz renk arka plan seç veya medyanı yükle. Sahne zaman çizelgesinde sıralama, görüntü, video başlangıcı, kadraj ve sessiz süreyi belirle. Kesme, karanlığa veya beyaza geçiş; ses ve altyazı sürelerini korur.
- **Voice Studio:** mevcut sesleri dinle, ara, konuşma hızını ayarla. Kendi ses kaydını veya izinli fon müziğini yükleyebilirsin. Klasik yerel sesler sentetiktir. Dinlediğin sesi A/B karşılaştırması için sabitle. Neural voice library üzerinden lisans kartını inceleyip seçtiğin Türkçe/İngilizce Piper sesini bir kez indir veya güvenilir ZIP paketi içe aktar. İndirme internet gerektirir; seslendirme cihazda çalışır. Sinir ağı sesleri pakete dahil değildir.
- **Clip Finder:** uzun video yükle; denge, konuşma veya görsel hareket modunu seç. Varsa SRT veya yerel Whisper modeli ekle. Gerçek video karelerini, göreceli etkinlik grafiğini ve kesit aralıklarını incele. 540×960 taslak ön izlemesi al; istersen en fazla 12 kesiti (toplam 10 dakika) kuyruğa ekleyip ayrı MP4/SRT ve manifest içeren ZIP olarak dışa aktar. Bağlama bağımlı açılışlar ve uzun konuşma boşlukları ayrıca işaretlenir. Seçili klibe göre sıfırdan başlayan SRT metnini düzeltip kuyruğa ekleyebilirsin. Öneri puanı izlenme tahmini değildir.
- **Caption editor:** yazı boyutu ve konumu, kelime ve zaman düzeltme, okuma hızı uyarıları, doğrudan SRT düzenleme. Sesi ve sahneleri yeniden üretmeden altyazısız ana kopyadan revizyon al. v0.4 çıktıları için önce bir kez v0.5 veya daha yeni sürümle yeniden üret.
- **Projects:** ilk kez isim verip kaydet, sonraki düzenlemeler otomatik kaydedilir. Sahneler, ses ayarları, medya referansları, klip analizi ve kuyruk tekrar açılabilir. Eski sekmelerin daha yeni kayıtları ezmesi engellenir. Kaydedilen proje aynı bilgisayardaki veri klasörüne bağlıdır; taşımak/yedeklemek için tüm `data/` klasörünü koru.
- **Output review:** bitmiş MP4 veya toplu dışa aktarmanın ayrı kesitini gerçek dosya üzerinden ölç. Çözünürlük, FPS, kodek, LUFS, gerçek tepe seviyesi, sessiz/karanlık aralıklar ve SRT zamanlama/okuma hızı için kontrol raporu al. MP4, varsa SRT ve JSON raporu tek ZIP içinde değişmeden teslim edilir. Eşikler stüdyo hedefidir; platform onayı veya izlenme garantisi anlamına gelmez.
- **Portable project:** My Library içinde kaydedilmiş düzenlenebilir girdileri ve kendi kaynak medyanı ZIP olarak dışa aktar. İçe aktarımda dosya yolları, boyut, SHA-256 ve medya doğrulanır, yeni proje kimliği oluşturulur. Toplam kaynak medya sınırı 4 GiB. Analizler, klip kuyruğu/taslakları, önceki renderlar, altyazı revizyonları, yerel model yolları ve model ağırlıkları dahil değildir. Tam yedek için tüm veri klasörünü koru. Paketi paylaşmadan önce özel medya içerdiğini unutma.
- **Jobs:** bekleyen veya çalışan işlemleri iptal et. Bazı yapay zekâ işlemleri güvenli kontrol noktasına ulaşınca durur.
- **Publishing kit:** kendi metninden başlık, açıklama ve kapak üret; düzenleyip indir. Kapak düz renk veya kendi bitmiş video karesinden oluşturulur.

## İsteğe bağlı gelişmiş motorlar

Sanal ortamda `python -m pip install -r requirements-ai.txt` ile kurulabilir.
- **Piper:** lisansı uygun `.onnx` ve `.onnx.json` çifti `data/voices/` içine. Ses listesinde filtre ve yenileme; çok konuşmacılı modellerde ayrı sesler.
- **Whisper:** yerel model dizinini seçersen konuşma tanımaya dayalı kelime zamanları kullanılabilir. Model yoksa animasyonlu altyazı yaklaşık zamanlanır.
- **OpenCV:** yerel yüz algılama ile hareketli dikey kadraj. Yüz algılanmazsa merkez kadraj; deneysel ağız hareketi kadrajı konuşmakta olan kişiyi kesin belirleyemez. Her klibi elle kontrol et.

Modeller dahil değildir, gerçek ses modeli indirme ve uçtan uca sinir ağı/yüz algılama testleri bu ortamda çalıştırılamadı. İndirme çağrısı ve paket içe alma kontrollü dosyalarla test edildi. Hareketli kadraj kodlama testi kontrollü koordinatlarla başarılı. Her klip önerisini, sesi, altyazıyı, kadrajı ve ticari kullanım haklarını kontrol et. Viral olma garantisi yoktur. Medyan uzak sunucuya gönderilmez.
