import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import edge_tts

PORT = 5051

class TTSHandler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_POST(self):
        if self.path != "/v1/audio/speech":
            self.send_response(404)
            self._cors()
            self.end_headers()
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            text = data.get("input", "").strip()
            voice = data.get("voice", "zh-CN-YunxiNeural")
            speed = float(data.get("speed", 1.0))
            rate_str = f"{round((speed - 1.0) * 100):+d}%"

            async def synth():
                comm = edge_tts.Communicate(text, voice, rate=rate_str)
                buf = bytearray()
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        buf.extend(chunk["data"])
                return bytes(buf)

            audio_bytes = asyncio.run(synth())
            if not audio_bytes:
                raise RuntimeError("合成返回空音频，请检查文本或网络")

            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(audio_bytes)))
            self.end_headers()
            self.wfile.write(audio_bytes)
        except Exception as e:
            err_msg = json.dumps({"error": str(e)}, ensure_ascii=False).encode("utf-8")
            self.send_response(500)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(err_msg)))
            self.end_headers()
            self.wfile.write(err_msg)

if __name__ == "__main__":
    ver = getattr(edge_tts, "__version__", "unknown")
    print(f"🎙️ 本地 Edge-TTS 服务已启动 (edge-tts=={ver})：http://127.0.0.1:{PORT}/v1/audio/speech")
    ThreadingHTTPServer(("127.0.0.1", PORT), TTSHandler).serve_forever()