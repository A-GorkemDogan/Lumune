# Lumune

**Ekranının ışığı, odanda.** Lumune, renkli Yeelight ampulünün ekranındakini izlemesini sağlar: oyun, film, müzik klibi ya da masaüstün.

[English](README.md)

![Lumune ekranı izlerken](docs/screen-tr.png)

[<img src="docs/download-tr.png" width="300" alt="Windows için indir">](../../releases/latest/download/Lumune-Setup.exe)

Ücretsiz, Windows için. Başka bir şey kurman ya da koddan anlaman gerekmez.

## Neler yapar?

- **Ekranı izler.** Her şeyin ortalamasını alıp griye çevirmez; sahnenin havasını veren rengi bulur ve ona yumuşakça geçer. Sakin, Dengeli ya da Enerjik'i seç, istersen ayarı kendin yap.
- **Seçtiğin ekranda çalışır.** Dizüstü, monitör ya da televizyon. Lumune açıkken taktığın ekran kendiliğinden görünür, HDR renkleri doğru okunur.
- **Sevdiğin rengi tutar.** O anki rengi sabitle ya da Kendi rengim sayfasından kendin seç: istediğin renk ya da mum ışığından soğuk beyaza bir beyaz.
- **Işığı ay olarak gösterir.** Halka lambanın renginde parlar, içindeki ay o geceki gerçek evresindedir.
- **Işığını geri verir.** Durdurunca ampul önceki rengine ve parlaklığına döner.

Türkçe ve İngilizce konuşur.

## Benim ampulümde çalışır mı?

| Ampul | |
|---|---|
| Yeelight renkli ampul (model `color`) | Çalışır, bununla geliştirildi |
| Diğer renkli Yeelight ampul, şerit ve lambalar, Yeelight uyumlu renkli Xiaomi ampuller | Çalışması beklenir, henüz denenmedi |
| Yalnız beyaz yanan ampuller | Hayır, renk değiştiremezler |
| Philips Hue, WiZ, LIFX, Govee, Tapo, Tuya / Smart Life | Desteklenmiyor |

Başka bir Yeelight modelinde denersen, modeli ve sonucu yazan bir "issue" aç. Bu tablo ancak böyle büyür.

Windows 11 ya da Windows 10 yüklü, 64 bit bir bilgisayar gerekir. Lumune Windows 11'de yapıldı, Windows 10'da henüz denenmedi.

## Başlarken

1. **Kur.** Yukarıdaki indirme düğmesine bas, inen `Lumune-Setup.exe` dosyasını aç ve ayın ortasındaki *Kur*'a bas. Ay dolunca *Aç*'a bas.
2. **LAN Kontrolü'nü aç.** Telefonundaki Yeelight uygulamasında ampulünün ayarlarına gir ve *LAN Kontrolü*'nü aç. Bazı modellerde bu ayar yoktur, onlar kullanılamaz.
3. **Aynı ağda ol.** Bilgisayarın ve ampulün aynı ev ağına bağlı olmalı.
4. Açılan pencerede **ayın ortasına bas.** Lumune ampulünü arar, bulur ve bağlanır. Lamban yandığında hazırsın; sonraki açılışlarda *Başlat*'a basman yeter.

**Mavi bir "Windows kişisel bilgisayarınızı korudu" penceresi çıkarsa:** İmza sertifikasına para ödemeyen küçük, ücretsiz uygulamalarda çıkar. *Ek bilgi*'ye, sonra *Yine de çalıştır*'a bas. Ardından Windows kuruluma izin verip vermediğini sorar, *Evet*'e bas.

Işık açıkken pencereyi kapatırsan Lumune saatin yanında çalışmaya devam eder.

## Bir terslik olursa

- **Ampul bulunmuyor.** Elektriği açık mı, LAN Kontrolü açık mı, bilgisayarla aynı ağda mı, bak. Misafir ağları cihazları genelde birbirinden ayırır.
- **Ampul bulunuyor ama bağlanmıyor.** Uygulamayı yeniden kur; kurulum, ampulün bu bilgisayara ulaşmasına izin verir. Başka bir güvenlik duvarı ya da antivirüs kullanıyorsan orada da Lumune için izin ver.
- **Film izlerken ışık kararıyor.** Bazı yayın servisleri korumalı görüntüyü diğer uygulamalardan gizler, Lumune o zaman siyah ekran görür.
- **Işık çok kısık ya da çok parlak.** Parlaklık çizgisindeki iki halkayı kaydır. Biri en karanlık, diğeri en parlak sahnedeki ışığı belirler.

Uygulamayı kaldırmak için Windows *Ayarlar*'ında *Uygulamalar*'a gir, listede Lumune satırını bul ve *Kaldır*'a bas. Açılan pencerede ayın ortasına bir kez daha bas. Ayarların, sen işaretlemedikçe silinmez.

## Gizlilik

Lumune ekranından seyrek noktalar okur, tek bir renk bulur ve görüntüyü unutur. Görüntü kaydedilmez, hiçbir yere yollanmaz; ampulüne yalnız renk ve parlaklık gider.

- **İnternete bağlanmaz.** Yalnız ev ağındaki adreslerle konuşur, başka bir adrese bağlanması kodda engellidir. Hesap, reklam ve istatistik yoktur. Yeni sürüm çıkınca kendisi haber veremez, bu sayfadan bakman gerekir.
- **Bilgisayarında az şey tutar.** Ayarların, ampulünün adı ve ev ağındaki adresi yalnız kendi bilgisayarında durur. Kaldırırken *Ayarlarımı da sil*'i işaretlersen onlar da silinir.
- **LAN Kontrolü'nü bilerek aç.** Bu, ampulün kendi özelliğidir ve şifresizdir: açıkken aynı ağa bağlanan herkes lambanı görebilir ve değiştirebilir. Misafirlerin için modeminin misafir ağını kullan.

Dosyayı yalnız bu sayfadan indir. Bir güvenlik açığı bulursan [SECURITY.md](SECURITY.md) nasıl bildireceğini anlatır.

## Katkıda bulunmak ister misin?

Başka bir ampul markası ya da kendi dilini ekleyebilir, uygulamayı kendin derleyebilirsin: [CONTRIBUTING.md](CONTRIBUTING.md) (İngilizce). Bu sayfadaki yeşil *Code* düğmesi uygulamayı değil, kaynak kodunu indirir.

## Lisans

Lumune [MIT lisansıyla](LICENSE) yayımlanır. Qt for Python, NumPy ve Python ile yapıldı; [onların kendi lisansları var](licenses/README.md).

Lumune bağımsız bir projedir, Yeelight ya da Xiaomi ile bağlantısı yoktur.
