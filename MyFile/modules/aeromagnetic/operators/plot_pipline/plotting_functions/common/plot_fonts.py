from __future__ import annotations

import platform

import matplotlib.pyplot as plt


def setup_chinese_font() -> None:
    import matplotlib

    candidates = [
        "Microsoft YaHei",
        "SimHei",
        "SimSun",
        "KaiTi",
        "FangSong",
        "Noto Sans CJK SC",
        "Noto Sans CJK TC",
        "WenQuanYi Micro Hei",
        "Arial Unicode MS",
    ]
    if platform.system() == "Darwin":
        candidates.extend(["PingFang SC", "Heiti SC"])
    for font_name in candidates:
        try:
            matplotlib.font_manager.findfont(font_name, fallback_to_default=False)
            plt.rcParams["font.sans-serif"] = [font_name] + plt.rcParams.get("font.sans-serif", [])
            break
        except Exception:
            continue
    plt.rcParams["axes.unicode_minus"] = False
