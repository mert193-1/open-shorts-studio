# Open Shorts Studio — Türkçe hızlı başlangıç

Her konuya ve içerik üreticisine açık, yerel çalışan dikey video stüdyosu. Hazır örnek proje, kanal adı, konuya özel görsel veya müzik içermez.

[English](README.md) · [**Windows v0.9.0 ZIP**](https://github.com/mert193-1/open-shorts-studio/releases/download/v0.9.0/Open_Shorts_Studio_Windows_v0.9.0.zip) · [Sürüm sayfası](https://github.com/mert193-1/open-shorts-studio/releases/tag/v0.9.0) · [SHA-256](https://github.com/mert193-1/open-shorts-studio/releases/download/v0.9.0/Open_Shorts_Studio_Windows_v0.9.0.sha256) · [Katkı rehberi](CONTRIBUTING.md)

## Windows
1. ZIP'i yazılabilir bir klasöre tamamen çıkar.
2. **Install_Open_Shorts_Studio.cmd** dosyasına çift tıkla, kurulum istemlerini oku ve onayla.
3. Sonraki kullanımlarda Windows Başlat menüsünden Open Shorts Studio'yu aç. Terminali açık bırak.
4. Paylaşılan ZIP Windows CI ortamında kurulup medya motoru testiyle doğrulandı; fiziksel bilgisayarlardaki etkileşimli WinGet/Başlat menüsü deneyimine ilişkin geri bildirim bekleniyor.

## İlk halka açık betaya katkı

- [Windows kurulumunu kendi bilgisayarında test et](https://github.com/mert193-1/open-shorts-studio/issues/1).
- [Klavye erişilebilirliği](https://github.com/mert193-1/open-shorts-studio/issues/2), [Türkçe/İngilizce çeviri](https://github.com/mert193-1/open-shorts-studio/issues/3) veya [kesit önerilerinin ölçülebilir değerlendirmesi](https://github.com/mert193-1/open-shorts-studio/issues/4) için katkıda bulun.
- Uygulama işine yarıyorsa GitHub'da yıldız vererek başkalarının keşfetmesine yardımcı olabilirsin.

## Kullanım

- Üstteki EN/TR seçici ile arayüz dilini değiştir. Bazı dinamik teknik mesajlar İngilizce kalabilir.
- Önceki kurulumda AI motorlarını atladıysan Studio’yu kapatıp kurulum klasöründeki `Setup_AI_Engines.cmd` dosyasını çalıştır ve yeniden aç.
- Kesit Bulucu, umut veren etkinlik sinyallerini elle incelenecek zayıf eşleşmelerden ayırır; öneri viral olma garantisi değildir.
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
- **Whisper:** Kitaplığım → Konuşma modeli kitaplığında tiny, base veya small modelini seç, model kartını ve lisansını incele, yüklemeyi onayla. Var olan yerel model dizinini de kullanabilirsin. Model yoksa animasyonlu altyazı yaklaşık zamanlanır.
- **OpenCV:** yerel yüz algılama ile hareketli dikey kadraj. Yüz algılanmazsa merkez kadraj; deneysel ağız hareketi kadrajı konuşmakta olan kişiyi kesin belirleyemez. Her klibi elle kontrol et.

Modeller paket içinde değildir. v0.9.0 katalogdaki altı Piper sesinin (beş İngilizce, bir Türkçe) gerçek seslendirme, Whisper tiny model indirme ve konuşma tanıma, uzun video analizi, OpenCV yüz algılama ve dikey dışa aktarma testleri başarıyla gerçekleştirildi. Konuşma tanıma hatalı kelime üretebilir; base ve small modelleri ayrıca gerçek çıkarım testinden geçirilmedi. Her klip önerisini, sesi, altyazıyı, kadrajı ve ticari kullanım haklarını kontrol et. Viral olma garantisi yoktur. Medyan uzak sunucuya gönderilmez.

## Ücretsiz kurulum ve yayın öncesi kontrol

Open Shorts Studio'nun yerel sürümü için zorunlu abonelik veya ücretli API yoktur. Windows kurulumu için `setup_windows.bat`, macOS/Linux için `sh setup_unix.sh` kullan. İlk kurulum internet gerektirebilir; FFmpeg ve Python ayrıca kurulabilir. Model lisansları farklıdır ve üçüncü taraf servisleri dahil değildir.

Üstteki Media engine düğmesine tıklayarak System readiness ekranını aç. Gerçek bir H.264/AAC ve libass altyazılı test videosu kodlanır, depolama ve eksik motorlar listelenir. Terminalde `python app.py --check` çalışır. İsteğe bağlı motorların yükleme ve ses çözme kontrolleri de yapılır; bunlar her modelin çalışacağını garanti etmez. Uygulama yalnızca yerel bilgisayarda çalışır; doğrudan internete açmayın.

[GitHub Actions doğrulaması](https://github.com/mert193-1/open-shorts-studio/actions/workflows/release_verify.yml) Windows/macOS/Linux çekirdek testleri ile Linux entegrasyon ve Chromium arayüz testlerini geçti. v0.9.0 dağıtılan Windows ZIP dosyasının kurulumu da doğrulandı. İsteğe bağlı gelişmiş model çıkarım testleri Linux üzerinde ayrı gerçekleştirildi.

## Windows kurulum paketi (v0.9.0)

1. Windows ZIP paketini indir ve tamamen bir klasöre çıkar.
2. **Install_Open_Shorts_Studio.cmd** dosyasını çift tıkla. Kurulum Python/FFmpeg eksikse ücretsiz WinGet paketlerini önerir; ilk kurulumda internet gerekir. İsteğe bağlı yerel AI motorlarını seç.
3. Kurulum dosyaların bütünlüğünü denetler, kullanıcıya özel Python ortamı oluşturur ve gerçek altyazılı MP4 testi çalıştırır. Başarılı olursa Başlat menüsüne Open Shorts Studio kısayolunu ekler.
4. Sonraki kullanımlarda Windows Başlat menüsünden aç. Uygulama tarayıcıda çalışır ama video işleme cihazında yapılır. Terminal açık kalmalı.

Kurulum konumu: `%LOCALAPPDATA%/OpenShortsStudio`. Projeler, yüklenen videolar, ses modelleri ve çıktılar `data` klasöründedir. Yeni sürüm yüklenirken bu klasör korunur. Başarısız test önceki launcher'ı değiştirmez. Eski taşınabilir kurulumun veri klasörü otomatik taşınmaz; kurulu ilk kullanım öncesinde yedekten kopyalanabilir. Kaldırmak için kurulum klasöründeki `Uninstall_Studio.cmd` çalıştırılır; projeler ve medya silinmez.

Paket ücretli abonelik gerektirmez. Sesler ve konuşma modelleri ilk kurulumda otomatik yüklenmez; lisanslarını inceleyerek uygulama içinden indirilir. İmzalı MSI/EXE değildir; ZIP içindeki kurulum komut dosyasıdır. Windows CI kurulum ve kısayol oluşturma kontrolünü geçti; fiziksel bilgisayarlarda WinGet istemleri, kısayolun elle açılması ve donanım çeşitliliği için kullanıcı geri bildirimi gereklidir. Kurulum motorunun paket doğrulama, güncelleme ve başarısız kurulumdan geri dönme davranışı otomatik testlerle sınanmıştır.
