# -*- coding: utf-8 -*-
"""
かわいいPC構成メーカー  ―  パーツ画像 自動生成スクリプト
=========================================================
OpenAI の画像生成モデル「gpt-image-2」で、各パーツ＋完成PC3種のかわいいサムネ画像を作り、
images/ フォルダに <パーツID>.png として保存します（パーツ50点＋完成イメージ3点）。
保存した画像は「かわいいPC構成メーカー.html」を開くと自動でサムネに表示されます。

▼ 使い方（くわしくは「AI画像の作り方ガイド.md」を読んでね）
  1) OpenAI の APIキーを用意（https://platform.openai.com/ で発行・課金登録が必要）
  2) Python を入れて、ターミナルで:  pip install --upgrade openai
  3) APIキーを環境変数に設定:
       Windows (PowerShell):  $env:OPENAI_API_KEY = "sk-ここにキー"
       Mac/Linux:             export OPENAI_API_KEY="sk-ここにキー"
  4) このファイルと同じ場所で:    python generate_images.py
     ・ すでにある画像はとばします（途中から再開OK）
     ・ もう一度作り直したいとき:  python generate_images.py --force
     ・ 安く作りたいとき:          python generate_images.py --quality low
     ・ 1個だけ作り直したいとき:    python generate_images.py --only case-7

※ APIキーは絶対に他人に渡さない・HTMLファイルに書かないでね（環境変数だけでOK）。
"""

import os
import sys
import time
import base64
import argparse

# 共通の絵柄（全パーツで雰囲気をそろえるためのおまじない）
STYLE = (
    "Cute kawaii product render of a single PC computer part for a girl's pastel build. "
    "One object only, centered, isolated on a fully transparent background, "
    "soft even studio lighting, gentle soft shadow, clean glossy finish, slight 3/4 angle, "
    "high detail, photorealistic-yet-cute, soft pastel pink and white mood, "
    "no text, no words, no numbers, no watermark, no brand logos, no people, no hands. "
)

# パーツIDごとの「超精密プロンプト」。HTMLのIDと完全一致させること。
PROMPTS = {
    # ===== ケース =====
    "case-0": "a modern WHITE mid-tower PC case, dual-chamber design, two clear tempered-glass panels meeting at the front corner, minimalist clean white steel, soft pastel RGB fans glowing gently inside",
    "case-1": "a compact WHITE mid-tower PC case, single clear tempered-glass side panel, front mesh intake, simple clean white, soft white fans inside",
    "case-2": "a WHITE airflow PC case, clear tempered-glass side panel, large pre-installed ARGB fans glowing soft pastel, mesh top, clean white steel",
    "case-3": "a cute WHITE cube-style pillarless PC case, curved wraparound tempered glass on front and side, six soft-glowing pastel ARGB fans visible inside, rounded corners, showcase look",
    "case-4": "a soft PASTEL PINK mid-tower PC case, clear tempered-glass side panel, simple clean rectangular shape, adorable pastel pink steel, white and pink parts visible inside",
    "case-5": "a vivid BRIGHT PINK vertical octagonal-prism slim tower PC case, three tempered-glass panels, tall showcase design, glowing pastel parts inside",
    "case-6": "a PINK compact mini-tower PC case, pillarless with front and side tempered glass meeting at the corner, three soft-glowing pastel ARGB fans, cute pink steel",
    "case-7": "a dreamy STRAWBERRY-MILK pastel pink mid-tower PC case, large seamless wraparound panoramic tempered glass across front and side with no corner pillar, fishbowl showcase design, soft glowing pastel parts inside",
    # ===== CPU =====
    "ryzen5-8600g": "a small square desktop CPU processor chip, silver metal heat spreader with subtle engraved markings, gold contact hints, beside a tiny minimalist retail box",
    "ryzen5-7600": "a small square desktop CPU processor chip, silver metal heat spreader, clean, beside a tiny minimalist retail box",
    "ryzen7-7700": "a small square desktop CPU processor chip, silver metal heat spreader, premium look, beside a tiny minimalist retail box",
    "ryzen7-9700x": "a small square desktop CPU processor chip, silver metal heat spreader, newest generation feel, beside a tiny minimalist retail box",
    "ryzen7-7800x3d": "a small square gaming desktop CPU processor chip, silver metal heat spreader, premium gaming flagship feel, beside a tiny minimalist retail box",
    # ===== グラフィックボード =====
    "rtx3050-white-lp": "a small compact WHITE low-profile graphics card, short length, two small white fans, clean white shroud",
    "rtx4060-white-evo": "a WHITE dual-fan graphics card, clean white shroud with two white fans, medium size",
    "rtx4060-white": "a WHITE dual-fan graphics card, clean white shroud, two white fans, compact",
    "rtx4070s-white-evo": "a larger premium WHITE dual-fan graphics card, thick white shroud, two big white fans, high-end look",
    # ===== マザーボード =====
    "mobo-asrock-b650m-pg-riptide-wifi-white": "an all-WHITE square MicroATX motherboard, white PCB and white heatsinks, M.2 cover, RAM slots, Wi-Fi antenna ports, pristine white",
    "mobo-msi-b650m-project-zero-white": "an all-WHITE MicroATX motherboard with hidden rear connectors and no visible front cables, pristine white PCB and white heatsinks, ultra clean",
    "mobo-asrock-b650-steel-legend-wifi": "a WHITE and silver ATX motherboard, large white-silver heatsinks, sturdy premium build, RAM slots and M.2 covers",
    # ===== メモリ =====
    "crucial-16gb-single": "a single black DDR5 desktop RAM memory stick, low-profile black heatsink, standing upright",
    "cfd-w5u5600cs-16g": "two black DDR5 desktop RAM memory sticks side by side, simple black heatsinks",
    "crucial-cp2k16g56c46u5": "two black DDR5 desktop RAM memory sticks, sleek black heatsinks, premium",
    "cfd-w5u6000cs-16gc38f": "two DDR5 desktop RAM memory sticks with silver and copper-tone heatsinks",
    "corsair-vengeance-rgb-white": "two WHITE DDR5 desktop RAM memory sticks with white heatsinks and a soft glowing pastel RGB light bar across the top",
    # ===== ストレージSSD =====
    "crucial-p310-500gb": "a small M.2 NVMe SSD stick, blue circuit board with a memory chip and a controller, tiny gum-stick size",
    "crucial-p310-1tb": "a small M.2 NVMe SSD stick, blue circuit board with memory chips, tiny gum-stick size",
    "wd-black-sn770-1tb": "a small M.2 NVMe SSD stick, sleek black circuit board, gaming SSD, tiny gum-stick size",
    "wd-black-sn770-2tb": "a small M.2 NVMe SSD stick, black circuit board with chips, gaming SSD, tiny gum-stick size",
    "wd-black-sn850x-2tb": "a small premium M.2 NVMe SSD stick, glossy black circuit board, high-end gaming SSD, tiny gum-stick size",
    # ===== 電源ユニット =====
    "psu-cm-mwe650v3-white": "a WHITE ATX power supply unit, rectangular metal box with a large round fan grille on top, clean white",
    "psu-deepcool-pn650m-wh": "a WHITE modular ATX power supply unit, clean white metal box with a round fan grille, modular cable sockets",
    "psu-seasonic-coregx650-white": "a WHITE ATX power supply unit, rectangular box with a circular fan grille, clean white, modular sockets",
    "psu-corsair-rm750x-shift-white": "a WHITE modular ATX power supply unit, clean white box with a round fan grille, side-mounted cable sockets",
    "psu-seasonic-focusgx750-white": "a WHITE ATX power supply unit, sturdy white metal box with a circular fan grille, modular sockets",
    "psu-seasonic-focusgx850-white": "a WHITE high-capacity ATX power supply unit, white metal box with a circular fan grille, modular sockets",
    # ===== CPUクーラー =====
    "thermalright-pa120-white": "a WHITE dual-tower air CPU cooler, two white fans, tall aluminum heatsink fins, no lighting, clean white",
    "deepcool-ak400-wh": "a compact WHITE single-tower air CPU cooler, one white fan, white top cap, no lighting",
    "deepcool-ak500-digital-wh": "a WHITE air CPU cooler with a small digital temperature display on the top cap and soft glowing ARGB light strips on the sides",
    "deepcool-ls520-wh": "a WHITE 240mm AIO liquid CPU cooler, glossy round pump head with an infinity-mirror glow, two white ARGB fans mounted on a radiator",
    "nzxt-kraken-plus-240-rgb-white": "a WHITE 240mm AIO liquid CPU cooler, round LCD screen on the pump head showing a cute pastel image, two white fans on a radiator",
    # ===== モニター =====
    "monitor-japannext-jn-ips238g165f-hsp-pk": "a cute PINK gaming monitor, about 24 inch, pink stand and pink bezel, soft pastel image on the screen",
    "monitor-japannext-jn-ips238g165f-hsp-w": "a WHITE gaming monitor, about 24 inch, white stand and thin white bezels, soft image on the screen",
    "monitor-pixio-px248-wave-white": "a WHITE gaming monitor, about 24 inch, white stand, thin bezels, small built-in speakers, soft image on the screen",
    "monitor-pixio-px278-wave-white": "a larger WHITE gaming monitor, about 27 inch, white stand, thin bezels, soft image on the screen",
    "monitor-japannext-jn-ips27g175u-w": "a premium WHITE 4K monitor, about 27 inch, white stand, very thin bezels, crisp soft image on the screen",
    # ===== キーボード・マウス・Webカメラ =====
    "logicool-pebble2-rose-set": "a cute dusty-ROSE PINK slim wireless keyboard with round low-profile keycaps and a matching rounded pebble-shaped rose pink wireless mouse, placed side by side",
    "logicool-c920n": "a small black clip-on webcam, simple rounded design",
    "logicool-pop-keys-rose": "a cute ROSE PINK mechanical keyboard with round retro circular keycaps and a matching round pink mouse",
    "logicool-c922n": "a small black streaming webcam on a small tripod, simple",
    "razer-quartz-pink-set": "a light QUARTZ PINK gaming keyboard with softly glowing keys and a matching pink gaming mouse",
}

# ===== 完成PC（プリセット）の「最終形態」イメージ =====
# プリセットカード（ふんわりエントリー/きらきらスタンダード/とろけるハイスペック）のサムネに使う。
STYLE_BUILD = (
    "Cute kawaii hero render of a fully-built complete desktop gaming PC tower for a girl's pastel setup. "
    "One assembled PC case at a slight 3/4 angle with the clear tempered-glass side facing the viewer so the "
    "glowing interior parts are visible, isolated on a fully transparent background, soft even studio lighting, "
    "gentle soft shadow, clean glossy, high detail, dreamy and adorable, "
    "no text, no words, no watermark, no brand logos, no people, no hands. "
)
BUILD_PROMPTS = {
    "build-entry": (
        "a finished PASTEL PINK mid-tower gaming PC, a cozy simple first-PC build, clear glass side panel "
        "revealing a clean all-WHITE motherboard and a WHITE air-cooler tower with soft white fans, no big "
        "graphics card, tidy white cables, gentle soft pastel pink and white mood, cute and cozy"
    ),
    "build-standard": (
        "a finished PASTEL PINK mid-tower gaming PC, a balanced streamer build, clear glass side panel revealing "
        "a WHITE dual-fan graphics card, a WHITE CPU cooler with a small softly glowing round display, soft pastel "
        "ARGB glow inside, neat white cables, sparkly white-and-pink harmony"
    ),
    "build-high": (
        "a finished dreamy STRAWBERRY-MILK pastel pink showcase gaming PC with a large seamless wraparound "
        "panoramic glass across the front and side, revealing a big premium WHITE graphics card, a WHITE liquid "
        "cooler with a glowing infinity-mirror round pump, glowing WHITE RGB memory sticks, luxurious high-end "
        "fishbowl showcase, melty strawberry-milk pastel, premium and gorgeous"
    ),
}

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")


def main():
    ap = argparse.ArgumentParser(description="gpt-image-2 でパーツ画像を生成します")
    ap.add_argument("--quality", default="medium", choices=["low", "medium", "high"],
                    help="画質。安く済ませたいなら low（既定: medium）")
    ap.add_argument("--size", default="1024x1024", help="画像サイズ（既定: 1024x1024）")
    ap.add_argument("--sleep", type=float, default=13.0,
                    help="1枚ごとの待ち時間(秒)。低いプランは13秒推奨（既定: 13）")
    ap.add_argument("--force", action="store_true", help="既存画像も作り直す")
    ap.add_argument("--only", default=None, help="指定IDだけ生成（例: --only case-7）")
    args = ap.parse_args()

    if not os.environ.get("OPENAI_API_KEY"):
        print("！ APIキーが見つかりません。環境変数 OPENAI_API_KEY を設定してください。")
        print("   PowerShell:  $env:OPENAI_API_KEY = \"sk-...\"")
        sys.exit(1)

    try:
        from openai import OpenAI
    except ImportError:
        print("！ openai ライブラリが見つかりません。先に:  pip install --upgrade openai")
        sys.exit(1)

    client = OpenAI(max_retries=5)  # 429などは自動で再試行してくれます
    os.makedirs(OUT_DIR, exist_ok=True)

    all_items = ([(k, STYLE + v + ".") for k, v in PROMPTS.items()]
                 + [(k, STYLE_BUILD + v + ".") for k, v in BUILD_PROMPTS.items()])
    if args.only:
        all_items = [(k, p) for k, p in all_items if k == args.only]
        if not all_items:
            print(f"！ ID '{args.only}' はありません。")
            sys.exit(1)

    total = len(all_items)
    made = skipped = failed = 0
    print(f"★ {total}点を生成します（画質: {args.quality} / サイズ: {args.size}）\n")

    for idx, (pid, prompt) in enumerate(all_items, 1):
        path = os.path.join(OUT_DIR, f"{pid}.png")
        if os.path.exists(path) and not args.force:
            print(f"[{idx}/{total}] {pid} … すでにあるのでスキップ")
            skipped += 1
            continue

        ok = False
        for attempt in range(1, 6):
            try:
                result = client.images.generate(
                    model="gpt-image-2",
                    prompt=prompt,
                    size=args.size,
                    quality=args.quality,
                    background="transparent",
                    output_format="png",
                    n=1,
                )
                b64 = result.data[0].b64_json
                with open(path, "wb") as f:
                    f.write(base64.b64decode(b64))
                print(f"[{idx}/{total}] {pid} … OK 保存しました")
                ok = True
                made += 1
                break
            except Exception as e:
                wait = min(60, 2 ** attempt)
                print(f"[{idx}/{total}] {pid} … エラー(試行{attempt}/5): {e}  → {wait}秒待って再試行")
                time.sleep(wait)
        if not ok:
            failed += 1
            print(f"[{idx}/{total}] {pid} … ✗ 失敗（とばします。あとで --only {pid} で再挑戦できます）")

        if idx < total:
            time.sleep(args.sleep)  # レート制限よけのひと休み

    print(f"\n★ 完了！ 作成:{made}  スキップ:{skipped}  失敗:{failed}")
    print(f"  画像フォルダ: {OUT_DIR}")
    print("  『かわいいPC構成メーカー.html』を開くと、サムネに反映されます。")


if __name__ == "__main__":
    main()
