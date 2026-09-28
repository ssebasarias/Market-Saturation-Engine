"""ImageDownloader async: baja imágenes con aiohttp + keep-alive.

Reemplaza el ThreadPoolExecutor sync del vectorizer viejo:
    - aiohttp.ClientSession con keep-alive → reusa conexiones TCP/TLS
    - HTTP/2 cuando el server lo soporta → multiplexing real
    - asyncio.Semaphore controla la concurrencia (default 20 simultáneas)
    - Cada imagen se parse a PIL.Image en el momento de bajarla
    - Filtro: si dimensiones < MIN_IMAGE_PX_PER_SIDE, se descarta como
      "tiny thumbnail roto" (no aporta valor al vectorizer pero ocupa batch)

Flujo: el caller le pasa una lista de (image_id, product_id, url) y
recibe una lista de (image_id, product_id, PIL.Image | None).

Las URLs de ``product_images.url`` se leen con ``image_urls.image_url_candidates``
(H-216, D-184): el dominio de relleno ``cdn.example.com`` y las rutas relativas
cuelgan de ``IMAGE_CDN_BASE``; se prueba la URL guardada y, tras un 4xx, la clave
S3 codificada entera (H-220).
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
from dataclasses import dataclass
from typing import Iterable

import aiohttp
from PIL import Image
from yarl import URL

from saturation_engine.services.image_urls import image_url_candidates


logger = logging.getLogger("vectorizer")


MIN_IMAGE_PX_PER_SIDE = int(os.environ.get("VECTORIZER_MIN_IMAGE_PX", "200"))
DOWNLOAD_CONCURRENCY = int(os.environ.get("VECTORIZER_DOWNLOAD_CONCURRENCY", "20"))
DOWNLOAD_TIMEOUT_S = float(os.environ.get("VECTORIZER_DOWNLOAD_TIMEOUT_S", "10"))


@dataclass
class DownloadResult:
    image_id: int
    product_id: int
    image: Image.Image | None  # None si falló o fue filtrado
    reason: str | None = None  # razón si fue None (timeout, 404, too_small, etc.)
    # H-566: la product_images.url pedida (se guarda como image_embeddings.source_url) y si la imagen entra en el
    # centroide (las elegidas por image_selector; una imagen marcada que no lo está solo se re-vectoriza).
    source_url: str | None = None
    for_centroid: bool = True


class ImageDownloader:
    """Cliente async para bajar imágenes del CDN de marketplace.

    Uso (dentro de un loop async):
        async with ImageDownloader() as dl:
            results = await dl.download_batch([(img_id, prod_id, url), ...])
    """

    def __init__(
        self,
        concurrency: int = DOWNLOAD_CONCURRENCY,
        timeout_s: float = DOWNLOAD_TIMEOUT_S,
        min_image_px: int = MIN_IMAGE_PX_PER_SIDE,
    ) -> None:
        self._concurrency = concurrency
        self._timeout = aiohttp.ClientTimeout(total=timeout_s)
        self._min_px = min_image_px
        self._session: aiohttp.ClientSession | None = None
        self._semaphore = asyncio.Semaphore(concurrency)
        self.downloads_total = 0
        self.downloads_failed = 0
        self.skipped_too_small = 0

    async def __aenter__(self) -> "ImageDownloader":
        # Connector con pool grande y keepalive (reusa TCP/TLS entre requests).
        connector = aiohttp.TCPConnector(
            limit=self._concurrency * 2,
            limit_per_host=self._concurrency,
            ttl_dns_cache=300,
            enable_cleanup_closed=True,
        )
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; SaturationEngineVectorizer/1.0)",
            "Accept": "image/jpeg,image/png,image/webp,image/*,*/*",
        }
        self._session = aiohttp.ClientSession(
            connector=connector,
            timeout=self._timeout,
            headers=headers,
        )
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def download_batch(
        self,
        items: Iterable[tuple[int, int, str]],
    ) -> list[DownloadResult]:
        """Baja todas las imágenes de items en paralelo y retorna resultados.

        items: lista de (image_id, product_id, url).
        """
        items = list(items)
        tasks = [self._download_one(img_id, prod_id, url) for img_id, prod_id, url in items]
        results = await asyncio.gather(*tasks)
        for (_, _, url), res in zip(items, results):
            res.source_url = url
        return results

    async def _download_one(self, image_id: int, product_id: int, url: str) -> DownloadResult:
        self.downloads_total += 1
        if not url:
            self.downloads_failed += 1
            return DownloadResult(image_id, product_id, None, reason="empty_url")

        # H-216 / H-220: el dominio de relleno y las rutas relativas cuelgan de IMAGE_CDN_BASE; se pide primero
        # la URL guardada tal cual y, tras un 4xx, la clave S3 codificada entera.
        candidates = image_url_candidates(url)
        if not candidates:
            self.downloads_failed += 1
            return DownloadResult(image_id, product_id, None, reason="empty_url")

        raw, reason = None, "unknown"
        async with self._semaphore:
            for fetch_url in candidates:
                try:
                    assert self._session is not None
                    async with self._session.get(URL(fetch_url, encoded=True)) as resp:
                        if resp.status == 200:
                            raw = await resp.read()
                            break
                        reason = f"http_{resp.status}"
                        if not 400 <= resp.status < 500 or resp.status == 429:
                            break  # 5xx / 429: otra forma de la misma URL no lo arregla
                except asyncio.TimeoutError:
                    reason = "timeout"
                    break
                except Exception as exc:
                    logger.debug(f"[downloader] image_id={image_id} url={fetch_url} err={exc}")
                    reason = f"exception:{type(exc).__name__}"
                    break
        if raw is None:
            self.downloads_failed += 1
            return DownloadResult(image_id, product_id, None, reason=reason)

        # Parse a PIL.Image. RGB obligatorio para SigLIP. El original (y su BytesIO con los bytes crudos)
        # se cierra al salir del with: solo sobrevive la copia RGB (H-218).
        try:
            with Image.open(io.BytesIO(raw)) as src:
                img = src.convert("RGB")
        except Exception as exc:
            self.downloads_failed += 1
            logger.debug(f"[downloader] image_id={image_id} parse error: {exc}")
            return DownloadResult(image_id, product_id, None, reason="parse_error")
        finally:
            del raw

        # Filtro de tamaño mínimo.
        if img.width < self._min_px or img.height < self._min_px:
            self.skipped_too_small += 1
            size = f"{img.width}x{img.height}"
            img.close()
            return DownloadResult(image_id, product_id, None, reason=f"too_small_{size}")

        return DownloadResult(image_id, product_id, img)

    def stats(self) -> dict:
        return {
            "downloads_total": self.downloads_total,
            "downloads_failed": self.downloads_failed,
            "skipped_too_small": self.skipped_too_small,
            "success_rate": (
                (self.downloads_total - self.downloads_failed - self.skipped_too_small)
                / self.downloads_total
                if self.downloads_total else 0.0
            ),
        }
