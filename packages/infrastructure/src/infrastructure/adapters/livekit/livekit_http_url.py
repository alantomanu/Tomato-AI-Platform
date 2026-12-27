"""Map LiveKit client WebSocket URL to HTTP base URL for server API calls."""


def livekit_ws_to_http_base(ws_url: str) -> str:
    u = (ws_url or "").strip()
    if u.startswith("wss://"):
        return "https://" + u.removeprefix("wss://")
    if u.startswith("ws://"):
        return "http://" + u.removeprefix("ws://")
    return u
