# stealth-browser-mcp

Otomasyon tarayıcısıyla gezen bir ajan, sıradan sitelerde bot kontrollerine takılıyor. Bu MCP sunucusu ajana bilgisayarda zaten kurulu olan tarayıcıyı (Edge, Chrome veya Brave) kalıcı bir profille verir ve pencereyi ekran dışına park eder, böylece göze çarpmaz. Bir sayfa bot doğrulaması ya da CAPTCHA çıkardığında sunucu bunu bildirir. Ajan doğrulama ya da giriş için sana ihtiyaç duyduğunda `browser_handoff` çağırır, pencere ekrana gelir, adımı sen yaparsın, ajan devam eder.

Sunucu hiçbir doğrulamayı çözmeye çalışmaz. Bir sayfa doğrulama ekranı olduğunda `browser_navigate` ajana şunu döndürür (bir alıntıdır, biçim `server.py`'den):

```
URL: https://example.com/
Title: Just a moment...
HTTP status: 403
BOT CHALLENGE / CAPTCHA DETECTED: title: Just a moment...; HTTP 403 with a near-empty page
Do not try to solve or bypass it. Call browser_handoff so the user can handle it.
```

Bu satırlardan sonra raporda sayfa içeriğinin güvenilmeyen web verisi olduğunu söyleyen bir satır, ardından sayfanın `[ref=e12]` gibi ref'li erişilebilirlik ağacı gelir. `browser_snapshot` geçerli sayfa için aynı raporu verir, yalnız HTTP durumu satırı olmaz.

Ajan sonra bir gerekçeyle `browser_handoff` çağırır. Pencere ekrana gelir ve öne çıkar, ajan senden adımı yapmanı ister, onayından sonra `browser_snapshot` ve `browser_hide` çağırır. Çerezler ve girişler profilde kalır, sonraki ziyaret kaldığı yerden başlar.

Motor [Patchright](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright-python): Playwright'ın otomasyon izlerini kaldıran bir çatalı. Paketlenmiş tarayıcı yerine kurulu gerçek tarayıcıyı sürer. Tıklamalar iki parçalı bir fare yolu izler, yazarken tuş aralıkları değişir.

## Kurulum

Python 3.11 veya üstü ile kurulu bir Edge, Chrome ya da Brave gerekir.

```powershell
git clone https://github.com/parttimegod/stealth-browser-mcp
cd stealth-browser-mcp
python -m venv .venv
.venv\Scripts\python -m pip install -e .
claude mcp add -s user stealth-browser -- "$PWD\.venv\Scripts\python.exe" -m stealth_browser_mcp
```

Stdio sunucusu başlatabilen her MCP istemcisi aynı şekilde çalışır. Komut `python -m stealth_browser_mcp` ya da pip'in kurduğu `stealth-browser-mcp` betiğidir.

Ayarlar ortam değişkenleridir ve sunucu başlarken okunur:

| Değişken | Varsayılan | Anlamı |
|---|---|---|
| `SBM_CHANNEL` | `msedge` | `msedge`, `chrome`, `brave` (standart kurulumu bulur) veya `chromium` (Patchright'ın paketlediği) |
| `SBM_EXECUTABLE` | yok | Chromium tabanlı herhangi bir tarayıcının yolu. `SBM_CHANNEL`'ı geçersiz kılar |
| `SBM_OFFSCREEN` | `1` | `0`: pencere ekranda açılır |
| `SBM_HEADLESS` | `0` | `1`: headless. Siteler daha kolay fark ediyor, önermiyorum |
| `SBM_PROFILE_DIR` | `%LOCALAPPDATA%\stealth-browser-mcp\profile` | Kalıcı profil klasörü |

`SBM_CHANNEL=brave` iken sunucu `brave.exe`'yi Program Files'ta veya yerel uygulama klasöründe bulamazsa başlarken durur. O durumda `SBM_EXECUTABLE` ver.

## Araçlar

Argümanlar varsayılanlarıyla yazıldı. Varsayılanı olmayan argüman zorunludur.

- `browser_navigate(url, wait_until="load", max_chars=8000)`: geçerli sekmede URL açar. `wait_until` değeri `load`, `domcontentloaded` ya da `networkidle`. Şeması olmayan URL'ye `https://` eklenir.
- `browser_snapshot(max_chars=15000)`: geçerli sayfanın raporu, yukarıda anlatıldığı gibi.
- `browser_get_text(selector="body", max_chars=20000)`: CSS seçicisinin ilk eşleşmesinin görünen metni.
- `browser_click(ref=None, selector=None, button="left", double=False, snapshot=True)`: ref'e ya da CSS seçicisine insan benzeri bir fare yoluyla tıklar. `ref` ile `selector`'dan biri gerekir, ikisi de verilirse `ref` geçerli olur.
- `browser_type(text, ref=None, selector=None, clear=True, submit=False, snapshot=True)`: alana tıklar ve tuş aralıklarını değiştirerek yazar. `clear` önce alanı boşaltır, `submit` sonda Enter'a basar.
- `browser_press(key, snapshot=False)`: odaktaki elemente bir tuşa ya da tuş birleşimine basar, örneğin `Enter` veya `Control+A`.
- `browser_select(values, ref=None, selector=None)`: `<select>` içinde değer ya da etiketle seçim yapar. `values` bir listedir.
- `browser_hover(ref=None, selector=None)`: fareyi elementin üzerine getirir.
- `browser_scroll(direction="down", amount=700)`: fare tekerleğiyle kaydırır. `direction` `up` ya da `down`, `amount` piksel.
- `browser_wait(seconds=None, text=None, timeout=30)`: `seconds` verilirse o kadar bekler, en fazla 30 saniye (ikisi de verilmezse 1 saniye). `text` verilirse metin görünene kadar, en çok `timeout` saniye bekler. 30 saniyelik sınır yalnızca sabit beklemeler içindir, metin bekleme süresi için geçerli değildir.
- `browser_screenshot(full_page=False)`: görünen alanın ya da tüm sayfanın JPEG'i.
- `browser_navigate_back()`: geçmişte geri gider.
- `browser_tabs(action="list", index=None, url=None)`: `action` değeri `list`, `new` (isteğe bağlı `url`), `select` (`index` gerekir) ya da `close` (`index`, varsayılan geçerli sekme).
- `browser_handoff(reason)`: pencereyi ekrana getirir, sen devralırsın. `reason` sana iletilir, yanıtta yapılandırılmış tarayıcının adı geçer.
- `browser_hide()`: pencereyi yine ekran dışına park eder. Tarayıcı çalışmaya devam eder.
- `browser_status()`: motor, mod, profil ve geçerli sayfa.
- `browser_close()`: tarayıcıyı kapatır. Profil diskte kalır.

`browser_click` ve `browser_type` içindeki `snapshot=True`, işlemden sonra sayfa raporunu döndürür. `browser_get_text` ve snapshot'lar, içeriğin güvenilmeyen web verisi olduğunu belirten bir satırla başlar.

## Bir kez giriş yapmak

Brave ve Chrome çerezleri ve kayıtlı şifreleri *app-bound encryption* ile şifreler. Bunları yalnızca normal açılan tarayıcı çözebilir, bu yüzden kopyalanan profildeki girişler taşınmaz. 2026-12-05'te gerçek bir Brave profilinin kopyasıyla denedim ve çerezlerin ya da kayıtlı şifrelerin hiçbiri kullanılamadı.

Sunucunun kendi penceresinde açılan oturumlar ise kalıcıdır. Önce sunucunun tarayıcısını kapat (`browser_close`), sonra aynı profili ekranda aç ve giriş yap:

```powershell
python -m stealth_browser_mcp.login youtube.com github.com
```

Pencere bu sitelerle açılır. İşin bitince kapat. Oturum sırasında `browser_handoff` aynı işi görür.

`login.py` `SBM_CHANNEL` ve `SBM_PROFILE_DIR` değerlerini kendi ortamından okur. Sunucunun kullandığı profili ancak iki program da aynı değerleri alırsa doldurur. `brave-login.ps1` `SBM_CHANNEL=brave` ve `SBM_PROFILE_DIR=%LOCALAPPDATA%\stealth-browser-mcp\brave-profile` değerlerini ayarlar ve bu klasördeki `.venv`'i başlatır. Sunucuyu aynı iki değerle kaydet:

```powershell
claude mcp add -s user -e SBM_CHANNEL=brave -e "SBM_PROFILE_DIR=$env:LOCALAPPDATA\stealth-browser-mcp\brave-profile" stealth-browser -- "$PWD\.venv\Scripts\python.exe" -m stealth_browser_mcp
.\brave-login.ps1 youtube.com github.com
```

Varsayılan Edge kurulumunda iki değişkeni de ayarlamadan `python -m stealth_browser_mcp.login` çalıştır.

## Neden bu motor

2026-12-05'te dört tespit sayfasını (deviceandbrowserinfo, sannysoft, browserscan, CreepJS) her motordan aynı ölçüm koduyla geçirdim: [bench/engines_bench.py](bench/engines_bench.py). Tablo iki turun ikincisini gösteriyor, kaynağı `bench/results-2026-12-05` içindeki dosyalar.

| Motor | Mod | deviceandbrowserinfo | sannysoft hata | browserscan | CreepJS headless / stealth |
|---|---|---|---|---|---|
| **Patchright + Edge** | görünür | temiz | 0 | Normal | 0% / 0% |
| **Patchright + Edge** | ekran dışı | temiz | 0 | Normal | 0% / 0% |
| Patchright + Edge | headless | bot (`hasBotUserAgent`) | 3 | Robot | 67% / 0% |
| Zendriver + Edge | görünür | bot (`hasInconsistentWorkerValues`) | 0 | Normal | 0% / 0% |
| Zendriver + Edge | ekran dışı | bot (`hasInconsistentWorkerValues`) | 0 | Normal | 0% / 0% |
| Zendriver + Edge | headless | temiz | 0 | Normal | 33% / 0% |

Betik fingerprint.com'u da açıyor ama o sütunu tabloya almadım. Demo sayfasındaki `bot` alanını okuyor ve bu alanın siteyi ziyaret eden tarayıcıyı anlattığını doğrulayamadım.

`bench/results-2026-12-05-round1` içindeki ilk tur farklı çıktı. Orada deviceandbrowserinfo iki Patchright çalıştırmasını da `hasInconsistentWorkerValues` ile işaretledi, görünür Zendriver'ı işaretlemedi. İkinci turda tersi oldu. Yani deviceandbrowserinfo'nun tek bir çalıştırması iki motor için de kararlı değil.

Dosyaların kanıtlamadığı kendi gözlemim: ilk turdaki Patchright işaretleri, Patchright'a dil ve saat dilimi override'ı vermeyi bıraktıktan sonra kayboldu. Depodaki `engines_bench.py` bunları Patchright için ayarlamıyor.

Camoufox ve CloakBrowser için `bench/` içinde sonuç dosyası yok. İstisna, Camoufox'un açılamadığını kaydeden iki ilk tur dosyası (`BrowserType.launch: spawn UNKNOWN`). O gün denediğimde gördüklerim, kendi notlarımdan: camoufox-mcp-server 2.7.3 (Camoufox beta.28) headless modda bot olarak işaretlendi (`isPlaywright`) ve 2 sannysoft hatası verdi. Camoufox 158 beta.41 bu Windows'ta açılmadı (mozglue SxS hatası). CloakBrowser ücretsiz kullanımda bile lisans anahtarı istedi, ölçmedim.

Ekran görüntülerini depoya koymadım. Parmak izi siteleri ziyaretçinin IP adresini ve konumunu sayfada gösteriyor.

## Sınırlar ve adil kullanım

- Sunucu CAPTCHA çözmez ve bir doğrulamayı aşmaya çalışmaz. Doğrulamayı bildirir ve senin işlemini bekler.
- Doğrulama başlıklarını ve metinlerini, bilinen doğrulama çerçevelerini ve neredeyse boş sayfayla gelen 403, 429, 503 yanıtlarını algılar. Giriş sayfasını algılamaz. `browser_handoff`'u ne zaman çağıracağına ajan karar verir.
- Bir test sayfasında temiz çıkması gerçek bir site hakkında bir şey söylemez. Siteler kontrollerini değiştirir, yukarıdaki tablo tek makinede tek günün ölçümüdür.
- Gezdiğin her sitenin kullanım koşullarına ve robots kurallarına uy. Bir sitenin bilerek koyduğu korumayı aşmak için kullanma.
- Sayfa içeriği güvenilmeyen girdidir. Bir sayfada ajana ne yapacağını söyleyen metin olabilir. Sunucu metni güvenilmez diye işaretler, ajanın ve istemcisinin de öyle davranması gerekir.
- Araç çağrıları tek tarayıcıda sırayla çalışır. Profil başka bir işlem tarafından kilitliyse sunucu geçici bir profile düşer ve orada açılan oturumlar saklanmaz. Bir profil iki kez açılamaz.
- Windows'ta geliştirdim ve orada kullanıyorum. Brave'in otomatik bulunması yalnızca Windows kurulum klasörlerine bakar.

## Testler

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q
```

`tests/test_server.py` içindeki birim testleri tarayıcı ve ağ gerektirmez. Doğrulama algılamayı, ref ve URL işlemeyi, snapshot kısaltmayı, handoff mesajını ve ortam ayarlarını kapsar.

`tests/e2e.py` ayrı bir şey: MCP protokolü üzerinden gerçek tarayıcıları canlı tespit sayfalarında ve yerel bir formda çalıştırır, pytest onu toplamaz. Elle çalıştır: `python tests/e2e.py 3` (sayı tur sayısı). Geçici profil kullanır.

## Nasıl yapıldı

Kodun çoğunu yapay zeka kodlama ajanları yazdı, ben yönlendirdim. Aracın ne yapacağına ve hangi kurallara uyacağına ben karar verdim, her değişikliği gözden geçirip kabul ettim.

## Lisans

MIT, bkz. [LICENSE](LICENSE). İngilizce sürüm: [README.md](README.md).
