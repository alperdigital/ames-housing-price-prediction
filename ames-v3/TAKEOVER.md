# V3 devir teknik kaydı — 28 Kasım 2026

Başlangıç: `main` 08fe379, `v2` 7473f58, `v3` c607ab3. Çalışma dalı `resume/v3-p3`. `DEVAM.md` ve `protocol.md` gerçek kapsamı belirler; ayrı bir P0–P3 öncelik listesi bulunmadı. P3 burada üçüncü deney sürümüdür, sıfırdan bir proje değildir.

## Durum ve kapsam

- V1: XGBoost/LightGBM ve arşivde KAN; eski notebook metrikleri bağımsız yeniden üretim değildir. Modüler karşılaştırma V1'in güncel ölçüm kaynağıdır.
- V2: Beş katlı seçim, 20 deneme/model, dummy/Ridge/ağaç adayları, ortak 292 evlik değerlendirme tamamlanmış. Kaydedilmiş V1 ve V2 holdout metrikleri yeni ortamda dondurulmuş konfigürasyonların yeniden eğitimiyle aynı çıktı.
- V3: İki tekrar × beş dış kat, üç iç kat, temporal ve son değerlendirme için 12 seçim. Önceki checkpoint 640/960 deneme, 15/48 foundation tahmin grubu ve yedi sabit aday kaydı içeriyor. Son değerlendirme ve yayın bekliyor.
- Özgün checkpoint korunuyor. Yeni Linux x86_64/Python 3.12.14 ortamında eski Mac/Python 3.9 parmak izleri eşleşmedi; kayıtlar yeni anahtar altında tekrar üretilecek. Parmak izi kontrolleri kaldırılmadı.

## Teknik inceleme

| Alan | Durum / karar |
|---|---|
| Veri ve özellikler | `src/ames_data.py` literal `None` kategorisini `NA` ve boş hücrelerden ayırıyor; ID ayrım/doğrulama için kalıyor, model girdisinden çıkıyor. V2 sayısal medyan, ölçek ve kategorik dönüşümleri eğitim katında öğreniyor. V3 yapısal eksiklik, komşuluk medyanı ve eksiklik göstergesi ablasyonlarını karşılaştırıyor. |
| Leakage | İç/dış indeksler `design.py` üzerinden sabit. Hiperparametre seçimi iç katlarda. Karışım ağırlıkları iç OOF üzerinde çapraz öğreniliyor. Tarihsel 292 ev daha önce görülmüş; bağımsız prospektif test değildir. 2010 bölümü strestestidir; satış zamanı bilinen öznitelikler gelecekte kullanılabilirlik açısından ayrı risk. |
| Modeller | V1 XGBoost/LightGBM karşılaştırması korunuyor. V2 dört ayarlanan aile, dummy; V3 sabit CatBoost/Ridge, TabPFNv2 ve karışımlar. KAN eski V1 araştırma alternatifi, P3 protokolünün adayı değil; güncel ortamda KAN çalıştırılmadı. |
| Metrikler | `src/ames_metrics.py` eşlenmiş fiyat vektörlerini kontrol ediyor, dolar fiyatlarına bir kez `log1p` uyguluyor. RMSLE, MAE ve R² ayrı raporlanıyor; R² doğruluk yüzdesi değildir. |
| Çıkarım | `predict.py` tarihsel kohort ile bağımsız CSV tekil tahmini ayırıyor; TabPFN sorgu kohortuna bağlı ufak farklar gösterebilir. Son kayıtlar gerçek yeni çalışma ortamında ölçülecek. |
| Tekrar üretilebilirlik | `design.py` CSV SHA-256 ve sabit tohumlar, `recipe_cache.py` veri/kat/kod/ortam parmak izi kullanıyor. İki bağımlılık ortamı kuruldu ve ağırlık SHA-256 doğrulandı. |
| Notebook | Arşiv notebook'ları kanonik V3 eğitim hattı değildir. `run.py` ve `protocol.md` esas alınır. |
| CI/CD | GitHub Pages kaynakları başlangıçta mevcuttu, otomatik test hattı yoktu. `ames-v3.yml` ile V1 temel, V2/V3 testleri ve portföy tutarlılık kontrolü eklendi. GitHub Actions üzerinde henüz çalışmadı; yayın testleri yeni doğrulanmış sonuçlardan önce geçmemelidir. |

## Başlangıç testleri

- V1 temel fonksiyonlar: 4/4 başarılı; import testi yalnızca KAN/Torch eksikliği nedeniyle başarısız (ayrı TabPFN ortamı mevcut; KAN ile karıştırılmadı).
- V2: 11/11 başarılı.
- V3: 36 test, 293 alt test başarısızlığı ve 3 hata. Başarısızlıklar eski portföy fiyatları, metrikler ve eksik `input_schema` kayıtlarına bağlı. Yeni yayın verileri üretilince tekrar çalıştırılacak; testler gevşetilmedi.
- Yeni receipt cache regresyon testi başarılı. Doğrulama artık önceki makinenin sabit cache anahtarlarına bağımlı değil; eski tekil sorgu fiyatları yeni sonuç gibi kullanılmıyor.

## Sıradaki adımlar

1. Tam protokol çalışmasını tamamla; yeni 12 × 80 denemeyi ve 48 foundation grubunu doğrula.
2. Receipt/tekil sorgu doğrulamasını tamamla, eski sonuçların üstüne yalnızca doğrulanmış çıktıları al.
3. Ortak üç sürüm karşılaştırmasını ve portföyü üret; tüm yayın sözleşmesi testlerini çalıştır.
4. Yeni sonuçların kaynaklarını, çalışma ortamını ve seçme kuralını dokümante et; yerel commit ve uzak dal durumunu ayrı doğrula.

GitHub issue ve PR sorguları boş döndü; devam kaydı ve commit geçmişi işin kaynağı olarak kullanıldı.

Linux koşusunda 12/12 arama (960/960 deneme) tamamlandı. `checkpoint/linux/` ayrı veri-only snapshot; geri yükleme denemesi 12 arama, 28 aday ve 1 foundation grubunu doğruladı. 32 V3 çekirdek testi geçti; 5 yayın testi yeni deney çıktıları bekliyor. Eski yayımlanan portföyün 292 satırı iki görünümde tarayıcıda doğrulandı.

## Nihai yerel doğrulama (28 Kasım 2026)

960/960 deneme, 48/48 TabPFN çalışma grubu, 12/12 bölüm, 2.336 dış tahmin, 136 zamansal ve 292 tarihsel satış doğrulandı. TabPFNv2 nihai adaydır; ortak holdout RMSLE 0,1183383, MAE 12.906,07 USD, R² 0,9380628. Önceden kaydedilen terfi kuralı karşılandı (dış RMSLE %17,57 azaldı, MAE %18,80 azaldı). V1 temel 4/4, V2 11/11, V3 39/39 ve iki görünümde 292/292 tarayıcı sözleşmesi başarılı. KAN arşiv modeli doğrulanmadı. README üreticisi, ayarlanmayan dummy ailesinin boş Optuna geçmişini kabul edecek şekilde düzeltildi; dört aranan ailenin 20 deneme kontrolü korundu. Portföy bağlantıları güncel depo adını kullanıyor.

Yayın öncesi Linux checkpoint'i tamamlanan 960 deneme, 96 aday ve 48 TabPFN grubuyla güncellendi; arşiv bütünlüğü ve geri yükleme regresyon testleri başarılı.
