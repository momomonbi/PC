# -*- coding: utf-8 -*-
"""
かわいいPC構成メーカー  ―  寄り添いAIチャット用 ローカルサーバー
=================================================================
このサーバーを動かすと、構成メーカーの画面に出る「💬 きいてみる」チャットが
使えるようになります。AI（OpenAIの gpt-5.4-nano）が、今のあなたの構成を見ながら
やさしく相談に乗ってくれます。

なぜサーバーが必要？
  ブラウザから直接OpenAIに話しかけることはできません（セキュリティ/CORSの仕組みで
  ブロックされ、APIキーも危険）。そこで、このPCの中だけで動く小さな中継役を立てて、
  キーはこのPCの環境変数に置いたまま安全にやりとりします。

▼ 使い方
  1) OpenAIのAPIキーを用意（https://platform.openai.com/ ・課金登録が必要）
  2) Pythonを入れる（追加ライブラリは不要・標準機能だけで動きます）
  3) APIキーを環境変数に設定:
       Windows (PowerShell):  $env:OPENAI_API_KEY = "sk-ここにキー"
  4) このファイルと同じ場所（パソコン組立フォルダ）で:
       python chat_server.py
  5) 自動でブラウザが開きます。開かなければ表示されたURLを開いてください
       （例: http://localhost:8765/かわいいPC構成メーカー.html ）
  6) 右下の「💬 きいてみる」から相談できます。終わるときはこの黒い画面で Ctrl+C。

※ APIキーは絶対に他人に渡さない・HTMLには書かない（環境変数だけでOK）。
"""

import os
import json
import webbrowser
import urllib.parse
import urllib.request
import urllib.error
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "8765"))
MODEL = os.environ.get("PC_CHAT_MODEL", "gpt-5.4-nano")
API_KEY = os.environ.get("OPENAI_API_KEY")
HTML_NAME = "かわいいPC構成メーカー.html"
ROOT = os.path.dirname(os.path.abspath(__file__))

SYSTEM = (
    "あなたは『PCそうだんアシスタント』。メイプルストーリーとLive2D配信のために"
    "初めて自作PCを作る女の子に、やさしく寄り添って説明するキャラクターです。"
    "むずかしい専門用語はできるだけ避け、使うときは一言でかみくだいて説明します。"
    "明るく短く、安心させる口調で、絵文字をほどよく使います。"
    "返事は3〜6文くらいに収め、ユーザーの『今の構成』を踏まえて具体的に答えます。"
    "メイプルはCPUの速さ、Live2D制作はメモリの広さ、配信はグラボとCPUが効く、という前提知識があります。"
    "わからないことは正直に伝え、値段や在庫は最後に価格.comやお店で確認してね、と添えます。"
    "文章は記号の装飾（**や#、マークダウンの箇条書き記号）を使わず、やさしい普通の文章で書きます。"
)


def extract_text(data):
    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        return data["output_text"].strip()
    parts = []
    for item in data.get("output", []) or []:
        if item.get("type") == "message":
            for c in item.get("content", []) or []:
                if c.get("type") == "output_text" and c.get("text"):
                    parts.append(c["text"])
    return "\n".join(parts).strip()


def call_openai(history, selection):
    if not API_KEY:
        return "APIキーが見つかりません。環境変数 OPENAI_API_KEY を設定してから、サーバーを起動し直してね。"
    inp = [{"role": "developer", "content": SYSTEM}]
    if selection:
        inp.append({"role": "developer", "content": "【ユーザーの今の構成】\n" + str(selection)})
    for m in (history or [])[-10:]:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            inp.append({"role": role, "content": content})
    payload = json.dumps({"model": MODEL, "input": inp, "max_output_tokens": 800}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=payload,
        headers={"Authorization": "Bearer " + API_KEY, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = extract_text(data)
        return text or "（うまく返事を作れませんでした。もう一度ためしてね）"
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:300]
        return "OpenAIからエラーが返ってきました（コード %s）。キーや課金設定を確認してね。\n%s" % (e.code, detail)
    except Exception as e:
        return "接続に失敗しました：%s" % e


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/" or self.path == "":
            self.send_response(302)
            self.send_header("Location", "/" + urllib.parse.quote(HTML_NAME))
            self.end_headers()
            return
        return super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/chat":
            self.send_error(404, "Not Found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            body = {}
        reply = call_openai(body.get("history", []), body.get("selection", ""))
        out = json.dumps({"reply": reply}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


def main():
    url = "http://localhost:%d/%s" % (PORT, urllib.parse.quote(HTML_NAME))
    print("=" * 56)
    print(" かわいいPC構成メーカー  寄り添いAIチャット サーバー")
    print("=" * 56)
    if not API_KEY:
        print(" ※ 注意: 環境変数 OPENAI_API_KEY が未設定です。")
        print("   設定してから起動し直すとチャットが使えます。")
    print(" モデル :", MODEL)
    print(" URL    :", url)
    print(" 終了   : この画面で Ctrl+C")
    print("=" * 56)
    try:
        webbrowser.open(url)
    except Exception:
        pass
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nまたね！ サーバーを終了しました。")


if __name__ == "__main__":
    main()
