from __future__ import annotations
import asyncio, os, time
from pathlib import Path
from typing import Any
import httpx
class VietMapError(RuntimeError): pass
def _configured_key():
    value=os.getenv("VIETMAP_API_KEY")
    if value: return value
    from src.env_files import dotenv_enabled
    if not dotenv_enabled(): return None
    env_path=os.getenv("ADDRESSBRIDGE_ENV_FILE", str(Path(__file__).resolve().parents[2]/".env"))
    try:
        for line in open(env_path, encoding="utf-8"):
            if line.strip().startswith("VIETMAP_API_KEY="):
                return line.strip().split("=",1)[1].strip().strip('"\'') or None
    except OSError: pass
    return None
class VietMapClient:
    """Key-safe adapter. Responses are provider candidates, never verified mappings."""
    BASE = "https://maps.vietmap.vn/api"
    _cache: dict[tuple[str, tuple[tuple[str, str], ...]], tuple[float, Any]] = {}
    def __init__(self, api_key=None, *, timeout=5.0, min_interval=0.1, retries=1, cache_ttl=300.0):
        self.api_key = api_key or _configured_key(); self.timeout=timeout; self.min_interval=min_interval; self.retries=retries; self.cache_ttl=cache_ttl; self._last_call=0.0
    async def _get(self, path: str, params: dict[str, Any]) -> Any:
        if not self.api_key: raise VietMapError("VIETMAP_API_KEY is not configured")
        cache_key=(path,tuple(sorted((str(k),str(v)) for k,v in params.items())))
        cached=self._cache.get(cache_key)
        if cached and time.monotonic()-cached[0] <= self.cache_ttl: return cached[1]
        delay=self.min_interval-(time.monotonic()-self._last_call)
        if delay>0: await asyncio.sleep(delay)
        for attempt in range(self.retries+1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client: response=await client.get(f"{self.BASE}{path}", params={**params,"apikey":self.api_key})
                self._last_call=time.monotonic()
                if response.status_code in {429,500,502,503,504} and attempt<self.retries: await asyncio.sleep(.2*(2**attempt)); continue
                response.raise_for_status(); data=response.json()
                if not isinstance(data,(dict,list)): raise VietMapError("invalid JSON schema")
                self._cache[cache_key]=(time.monotonic(),data)
                return data
            except (httpx.HTTPError, ValueError) as exc:
                if attempt>=self.retries: raise VietMapError("VietMap request failed") from exc
        raise VietMapError("VietMap request failed")
    async def address_migration(self, address, *, migrate_type=1, focus=None): return await self._get("/migrate-address/v3", {"text":address,"migrate_type":migrate_type,**({"focus":focus} if focus else {})})
    async def autocomplete(self, text, *, display_type=5, focus=None): return await self._get("/autocomplete/v4", {"text":text,"display_type":display_type,**({"focus":focus} if focus else {})})
    async def geocode(self, text, *, display_type=5): return await self._get("/search/v4", {"text":text,"display_type":display_type})
    async def place(self, ref_id, *, display_type=5): return await self._get("/place/v4", {"refid":ref_id,"display_type":display_type})

def validate_provider_payload(payload: Any, *, endpoint: str) -> list[dict[str, Any]]:
    items = payload if isinstance(payload, list) else [payload] if isinstance(payload, dict) else []
    if not items or not all(isinstance(x, dict) for x in items): raise VietMapError(f"{endpoint} returned invalid candidate schema")
    if isinstance(payload, dict) and payload.get("error"): raise VietMapError(f"{endpoint} returned provider error")
    return items
