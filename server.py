import os
import requests
import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

TWITTERAPI_KEY = os.environ["TWITTERAPI_KEY"]
MCP_TOKEN = os.environ["MCP_TOKEN"]

mcp = FastMCP(
    "twitter-media",
    host="0.0.0.0",
    stateless_http=True,
    json_response=True,
)

@mcp.tool()
def get_media_links(tweet_ids: str) -> list:
    """Return direct links for all media (photos, videos, GIFs) in the given
    comma-separated tweet IDs, in gallery order. Videos use the highest
    bitrate MP4; photos use full resolution."""
    r = requests.get(
        "https://api.twitterapi.io/twitter/tweets",
        headers={"X-API-Key": TWITTERAPI_KEY},
        params={"tweet_ids": tweet_ids},
        timeout=30,
    )
    r.raise_for_status()
    out = []
    for t in r.json().get("tweets", []):
        items = []
        for m in (t.get("extendedEntities") or {}).get("media", []):
            mp4s = [v for v in m.get("video_info", {}).get("variants", [])
                    if v.get("content_type") == "video/mp4"]
            if mp4s:
                best = max(mp4s, key=lambda v: v.get("bitrate", 0))
                items.append({
                    "type": "video" if m.get("type") == "video" else "gif",
                    "url": best["url"],
                })
            elif m.get("media_url_https"):
                items.append({
                    "type": "photo",
                    "url": m["media_url_https"] + "?name=orig",
                })
        if items:
            out.append({"tweet_id": t["id"], "media": items})
    return out

class TokenAuth(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.headers.get("authorization") != f"Bearer {MCP_TOKEN}":
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)

app = mcp.streamable_http_app()
app.add_middleware(TokenAuth)

if __name__ == "__main__":
    uvicorn.run(app, host="::", port=int(os.environ.get("PORT", 8080)))
