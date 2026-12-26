# Lumune

**Ekranının ışığı, odanda.** Lumune, renkli Yeelight ampulünün ekranındakini izlemesini sağlar: oyun, film, müzik klibi ya da masaüstün. Bilgisayar başında değilken aynı ışığı telefonundan ayarlarsın.

[English](README.md)

![Lumune ekranı izlerken](docs/screen-tr.png)

[<img src="docs/download-tr.png" width="300" alt="Windows için indir">](../../releases/latest/download/Lumune-Setup.exe)
[<img src="docs/download-android-tr.png" width="300" alt="Android için indir">](../../releases/latest/download/Lumune.apk)

Ücretsiz, Windows ve Android için. Koddan anlaman gerekmez.

## Neler yapar?

- **Ekranı izler.** Her şeyin ortalamasını alıp griye çevirmez; sahnenin havasını veren rengi bulur ve ona yumuşakça geçer. Sakin, Dengeli ya da Enerjik'i seç, istersen ayarı kendin yap.
- **Seçtiğin ekranda çalışır.** Dizüstü, monitör ya da televizyon. Lumune açıkken taktığın ekran kendiliğinden görünür, HDR renkleri doğru okunur.
- **Sevdiğin rengi tutar.** O anki rengi sabitle ya da Kendi rengim sayfasından kendin seç: istediğin renk ya da mum ışığından soğuk beyaza bir beyaz.
- **Renkler arasında akar.** İki ile altı arası renk ya da Kuzey ışığı, Köz gibi hazır bir takım seç, hızını ayarla. Işık her renkte bekler, uzak bir renge geçerken yumuşakça loşlaşır. Beğendiğin akışı kendi adınla sakla.
- **Işığı ay olarak gösterir.** Halka lambanın renginde parlar, içindeki ay o geceki gerçek evresindedir.
- **Işığını geri verir.** Durdurunca ampul önceki rengine ve parlaklığına döner.

Türkçe ve İngilizce konuşur.

## Telefonunda

![Telefonda Lumune: bir renk, bir akış ve ışık kapalıyken ay](docs/phone-tr.png)

Android uygulaması renk, beyaz ya da akış ayarlar, ışığı açıp kapatır. Ekranı izlemek için bilgisayar gerekir ama ikisi birlikte çalışır: ikisi de açıkken birinde yaptığın değişiklik diğerinde anında görünür. Bilgisayar ekranını izlerken telefondan bir ışık seçersen lambayı telefon devralır.

Android 8 ya da daha yenisi gerekir.

1. **Kur.** Bu sayfayı telefonunda aç, *Android için indir*'e bas ve inen `Lumune.apk` dosyasını aç. Uygulama Play Store'dan gelmediği için Android, tarayıcının uygulama kurmasına izin verip vermediğini sorar. İzin ver, geri dön ve *Yükle*'ye bas.
2. Henüz açmadıysan Yeelight uygulamasında ampulünün **LAN Kontrolü'nü aç.** Telefonun ve ampulün aynı ev ağında olmalı.
3. Uygulamayı aç ve **aya dokun.** Android 17'de telefonun *Yakındaki cihazlar* iznini sorar. Ev ağındaki cihazlara bu adı verir; izin olmadan uygulama ampule ulaşamaz.

**Yukarıdan indirdiğin panele düğme:** *Ampul* sayfasında *Hızlı ayarlara ekle*'ye bas, ışığı uygulamayı açmadan yakıp söndür. Bu satırı görmüyorsan Android sürümün 13'ten eskidir. Paneli aç, düzenleme düğmesine bas ve Lumune düğmesini panele sürükle.

Telefonda uygulamayı kapatınca akış sürer, çünkü onu ampul kendi başına yürütür.

## Benim ampulümde çalışır mı?

| Ampul | |
|---|---|
| Yeelight renkli ampul (model `color`) | Çalışır, bununla geliştirildi |
| Diğer renkli Yeelight ampul, şerit ve lambalar, Yeelight uyumlu renkli Xiaomi ampuller | Çalışması beklenir, henüz denenmedi |
| Yalnız beyaz yanan ampuller | Hayır, renk değiştiremezler |
| Philips Hue, WiZ, LIFX, Govee, Tapo, Tuya / Smart Life | Desteklenmiyor |

Başka bir Yeelight modelinde denersen, modeli ve sonucu yazan bir "issue" aç. Bu tablo ancak böyle büyür.

Bilgisayarda 64 bit Windows 11 ya da Windows 10 gerekir. Uygulama Windows 11'de yapıldı, Windows 10'da henüz denenmedi.

## Windows'ta başlarken

1. **Kur.** Yukarıdaki indirme düğmesine bas, inen `Lumune-Setup.exe` dosyasını aç ve ayın ortasındaki *Kur*'a bas. Ay dolunca *Aç*'a bas.
2. **LAN Kontrolü'nü aç.** Telefonundaki Yeelight uygulamasında ampulünün ayarlarına gir ve *LAN Kontrolü*'nü aç. Bazı modellerde bu ayar yoktur, onlar kullanılamaz.
3. **Aynı ağda ol.** Bilgisayarın ve ampulün aynı ev ağına bağlı olmalı.
4. Açılan pencerede **ayın ortasına bas.** Lumune ampulünü arar, bulur ve bağlanır. Lamban yandığında hazırsın; sonraki açılışlarda *Başlat*'a basman yeter.

**Mavi bir "Windows kişisel bilgisayarınızı korudu" penceresi çıkarsa:** İmza sertifikasına para ödemeyen küçük, ücretsiz uygulamalarda çıkar. *Ek bilgi*'ye, sonra *Yine de çalıştır*'a bas. Ardından Windows kuruluma izin verip vermediğini sorar, *Evet*'e bas.

Işık açıkken pencereyi kapatırsan Lumune saatin yanında çalışmaya devam eder.

## Bir terslik olursa

- **Ampul bulunmuyor.** Elektriği açık mı, LAN Kontrolü açık mı, bilgisayarınla ya da telefonunla aynı ağda mı, bak. Misafir ağları cihazları genelde birbirinden ayırır.
- **Ampul bulunuyor ama bağlanmıyor.** Uygulamayı yeniden kur; kurulum, ampulün bu bilgisayara ulaşmasına izin verir. Başka bir güvenlik duvarı ya da antivirüs kullanıyorsan orada da Lumune için izin ver.
- **Film izlerken ışık kararıyor.** Bazı yayın servisleri korumalı görüntüyü diğer uygulamalardan gizler, Lumune o zaman siyah ekran görür.
- **Işık çok kısık ya da çok parlak.** Parlaklık çizgisindeki iki halkayı kaydır. Biri en karanlık, diğeri en parlak sahnedeki ışığı belirler.

Uygulamayı kaldırmak için Windows *Ayarlar*'ında *Uygulamalar*'a gir, listede Lumune satırını bul ve *Kaldır*'a bas. Açılan pencerede ayın ortasına bir kez daha bas. Ayarların, sen işaretlemedikçe silinmez.

## Gizlilik

Lumune ekranından seyrek noktalar okur, tek bir renk bulur ve görüntüyü unutur. Görüntü kaydedilmez, hiçbir yere yollanmaz; ampulüne yalnız renk ve parlaklık gider.

- **İnternete bağlanmaz.** Yalnız ev ağındaki adreslerle konuşur, başka bir adrese bağlanması kodda engellidir. Hesap, reklam ve istatistik yoktur. Yeni sürüm çıkınca kendisi haber veremez, bu sayfadan bakman gerekir.
- **Telefonda çok az şey ister.** Konum, kamera, rehber ya da hesap istemez. Yalnız ev Wi-Fi'ını kullanır, mobil veriye hiç çıkmaz; seçtiğin ampulü ve son ışığını tutar, o kadar.
- **Bilgisayarında az şey tutar.** Ayarların, ampulünün adı ve ev ağındaki adresi yalnız kendi bilgisayarında durur. Kaldırırken *Ayarlarımı da sil*'i işaretlersen onlar da silinir.
- **LAN Kontrolü'nü bilerek aç.** Bu, ampulün kendi özelliğidir ve şifresizdir: açıkken aynı ağa bağlanan herkes lambanı görebilir ve değiştirebilir. Misafirlerin için modeminin misafir ağını kullan.

Dosyayı yalnız bu sayfadan indir. Bir güvenlik açığı bulursan [SECURITY.md](SECURITY.md) nasıl bildireceğini anlatır.

## Katkıda bulunmak ister misin?

Başka bir ampul markası ya da kendi dilini ekleyebilir, uygulamayı kendin derleyebilirsin: [CONTRIBUTING.md](CONTRIBUTING.md) (İngilizce). Bu sayfadaki yeşil *Code* düğmesi uygulamayı değil, kaynak kodunu indirir.

## Lisans

Lumune [MIT lisansıyla](LICENSE) yayımlanır. Windows'ta Qt for Python, NumPy ve Python, Android'de Kotlin ve Jetpack Compose ile yapıldı; [onların kendi lisansları var](licenses/README.md).

Lumune bağımsız bir projedir, Yeelight ya da Xiaomi ile bağlantısı yoktur.
