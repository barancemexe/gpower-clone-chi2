# HALLUCINATIONS: AI'ın yanıldığı yerler

## 1. `except*` bloğunda `return`

- **İddia:** Ajanın hata yakalama kodu `except* AuthenticationError: ... return 1` biçiminde yazıldı.
- **Gerçek:** Python `except*` içinde `return`, `break` ve `continue` kullanımına izin vermez.
- **Nasıl yakalandı:** İlk test çalıştırması: `SyntaxError: 'break', 'continue' and 'return' cannot appear in an except* block`.
- **Düzeltme:** `src/agent.py` içinde düz `except Exception` ve `ExceptionGroup` açma döngüsü.

## 2. `FastMCP`'nin güncel `mcp` paketinde bulunduğu varsayımı

- **İddia:** Tasarım `from mcp.server.fastmcp import FastMCP` satırına dayanıyordu ve paket sürümü sabitlenmeden kuruldu.
- **Gerçek:** `mcp` 2.x'te sınıfın adı `MCPServer` oldu; eski modül yok.
- **Nasıl yakalandı:** `mcp` 2.4.1 ile `ModuleNotFoundError: No module named 'mcp.server.fastmcp'`.
- **Düzeltme:** Bağımlılık `mcp>=1.10,<2` olarak sabitlendi. MCP katmanı sonradan alt düzey `Server` sınıfına taşındı.

## 3. Resmî kılavuzda bu testin bölümü olduğu varsayımı

- **İddia:** AI, G*Power kılavuzunda "Contingency tables" testinin bölüm ve sayfa numarasını aradı.
- **Gerçek:** 1 Haziran 2023 tarihli 85 sayfalık kılavuzda bu testin ayrı bölümü yok. "Contingency table" ifadesi yalnızca Fisher testi bölümünde geçiyor.
- **Nasıl yakalandı:** PDF'in tam metninde arama.
- **Düzeltme:** λ = w²N formülüne kaynak olarak G*Power 3 makalesinin 6. tablosu gösterildi.

## 4. Sözleşme görülmeden üretilen arayüz adları

- **İddia:** AI, elindeki özetten yola çıkarak `--family`, `--n-total`, `critical`, `INVALID_INPUT`, `MISSING_FIELD`, `chi2_contingency_power` adlarını kullandı; geçersiz girdinin çıkış kodunu 1 yaptı.
- **Gerçek:** `CONTRACT.md` 1.0.0 bunları `--test`, `--n_total`, `critical_chi2`, `INVALID_VALUE`/`OUT_OF_RANGE`/`INCONSISTENT`, `MISSING_PARAM`, `power_analysis` ve çıkış kodu 2 olarak tanımlıyor.
- **Nasıl yakalandı:** Kod sözleşmenin aslıyla karşılaştırıldı. Kendi testleri bu hatayı göstermedi, çünkü testler de aynı varsayımla yazılmıştı.
- **Düzeltme:** Motor arayüzü, CLI, MCP ve testler sözleşmeye göre yeniden yazıldı; 25 açık vektör teste eklendi.

## 5. `scipy` kullanan CLI'nin yeterince hızlı olduğu varsayımı

- **İddia:** İlk motor `scipy.stats` ile yazıldı; başlatma süresi hiç ölçülmedi.
- **Gerçek:** Yalnızca `import scipy.stats` 1,7–2,1 saniye sürdü; sözleşme her çağrıya 2 saniye tanıyor.
- **Nasıl yakalandı:** Sözleşme okununca süre ölçüldü.
- **Düzeltme:** Dağılımlar saf Python ile yazıldı; çağrı 0,2–0,3 saniyeye indi.
