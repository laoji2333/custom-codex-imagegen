#!/usr/bin/env python3
"""配置 CV Image Gen 的 API Key。"""

from __future__ import annotations

import argparse
from getpass import getpass
import sys

from generate_image import write_configuration


def prompt_api_key(use_gui: bool) -> str | None:
    if not use_gui:
        return getpass("请输入 API Key：")

    try:
        import tkinter as tk
        from tkinter import simpledialog
    except ImportError as exc:
        raise RuntimeError("当前 Python 不包含图形界面组件，请改用交互式终端配置。") from exc

    try:
        root = tk.Tk()
        try:
            root.withdraw()
            root.attributes("-topmost", True)
            return simpledialog.askstring(
                "CV Image Gen 配置",
                "请输入 CVAPI API Key：",
                show="*",
                parent=root,
            )
        finally:
            root.destroy()
    except tk.TclError as exc:
        raise RuntimeError("无法打开 API Key 配置窗口，请改用交互式终端配置。") from exc


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="配置 CV Image Gen 的 API Key。")
    parser.add_argument("--gui", action="store_true", help="打开隐藏输入的 API Key 配置窗口")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    print("正在为 CV Image Gen 配置 API 密钥，URL 已指定为：https://cvapi.vip/v1。")
    print("API Key 仅在本机配置界面输入，输入内容不会显示。")
    try:
        api_key = prompt_api_key(args.gui)
        if api_key is None:
            print("已取消配置。", file=sys.stderr)
            return 1
        destination = write_configuration(api_key)
    except (EOFError, KeyboardInterrupt):
        print("\n已取消配置。", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    print(f"配置已保存到：{destination}")
    print("请自行保护好这个 API Key，不要泄露给他人，否则造成的损失需要自行承担。")
    print("可运行 generate_image.py --check，在不发起 API 请求的情况下验证配置。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
