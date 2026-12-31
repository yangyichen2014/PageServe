# 本地 HTML 预览服务器

一个轻量的 Windows 本地 HTML 预览工具：一键把 HTML 文件托管到 `http://127.0.0.1:端口`，可选开放局域网访问（`192.168.x.x`），并支持通过 FRP 内网穿透把页面映射到公网。

界面采用深色主题，仅使用 **Python 标准库**（tkinter + http.server），无需安装任何第三方依赖即可从源码运行；也可以直接使用打包好的单文件 exe。

![界面预览](assets/screenshot.jpg)

## 功能特性

- **本地托管**：自定义 HTML 文件（或整个目录）与端口（1–65535），默认端口 `8000`，启动后可选自动打开浏览器。
- **局域网访问**：打开「允许局域网访问」后监听 `0.0.0.0`，自动检测并展示本机局域网 IP（优先 `192.168.x.x`），可一键复制局域网地址。
- **FRP 内网穿透**：
  - 启动时自动在程序目录创建 `FRP` 文件夹（已存在则不做任何改动）。
  - FRP 面板常驻显示；未检测到 `frpc` 时给出黄色提示和 GitHub 下载链接，检测到后即可填写令牌。
  - 支持直接填写令牌，或直接粘贴完整启动命令（如 `./frpc -t 令牌`），程序自动解析并执行 `frpc -t <令牌>`。
  - frpc 输出实时写入访问日志，面板状态显示「正在启动 → 已登录服务器 → 已连接，隧道已启动」或失败原因；停止服务 / 关闭窗口时自动结束 frpc 进程。
- **访问日志**：记录服务启动、局域网地址、目录、HTTP 请求（按状态码着色）以及 frpc 输出。
- **单文件 exe**：`dist/本地HTML预览服务器.exe`，双击即用，目标机器无需安装 Python。

## 快速开始

### 方式一：直接运行 exe（推荐给普通用户）

1. 下载 `dist/本地HTML预览服务器.exe`（Release 附件）放到任意目录，例如你的网页所在文件夹。
2. 双击运行。首次启动会在 exe 旁边自动创建 `FRP` 文件夹。
3. 点击「浏览…」选择要预览的 HTML 文件（若 exe 与 `index.html` 同目录，会自动填入）。
4. 按需修改端口、打开「允许局域网访问」或配置 FRP。
5. 点击「启动服务」，浏览器会自动打开页面（可在界面上关闭自动打开）。

### 方式二：从源码运行

需要 Python 3.9+（已在 Python 3.12 上测试），Windows 10/11 自带 tkinter。

```bat
:: 双击 serve.cmd 即可启动图形界面（内部调用 pythonw serve_gui.py）
serve.cmd

:: 或者手动运行
python serve_gui.py
```

命令行版本（无界面）：

```bat
python serve.py                          :: 托管脚本所在目录，默认 8000 端口
python serve.py path\to\page.html        :: 托管该文件所在目录并打开该文件
python serve.py some_dir                 :: 托管指定目录
python serve.py -p 5500                  :: 指定端口
python serve.py --no-open                :: 不自动打开浏览器
```

## FRP 内网穿透说明

1. 在程序目录的 `FRP` 文件夹中放入服务商提供的 `frpc.exe`（文件名带 `.exe` 或不带均可）。
   如果使用官方 frp，可到 <https://github.com/fatedier/frp> 下载对应平台版本。
2. 打开界面中的「启用 FRP 穿透」开关。
3. 在「令牌或命令」输入框里填写服务商后台提供的访问密钥（令牌），或者直接粘贴完整启动命令，例如：

   ```text
   ./frpc -t 12345:xxxxxxxx
   ```

   程序会自动提取 `-t` 后面的令牌，并以 `frpc -t <令牌>` 的方式启动。
4. 点击「启动服务」：
   - 本地服务与 FRP 隧道同时启动（如 `FRP` 目录中有 `frpc.toml` 等配置，frpc 以其所在目录为工作目录）。
   - 面板底部状态和「访问日志」会实时显示 frpc 的连接情况。
   - 点击「停止服务」或关闭窗口时，frpc 进程会被自动结束。

> 说明：本工具的 FRP 面板只负责把 `frpc` 作为子进程拉起并展示日志，具体的服务器地址、隧道类型、本地端口与远程端口等都在 FRP 服务商后台配置。仓库不包含任何 frp 二进制文件。

## 目录结构

```text
.
├── serve.py                  # 命令行服务器 + 公共函数（HTTP 处理器、端口绑定）
├── serve_gui.py              # 图形界面主程序（tkinter 自绘控件）
├── serve.cmd                 # Windows 双击启动脚本（调用 pythonw serve_gui.py）
├── index.html                # 默认示例页面
├── assets/
│   ├── app.ico               # 应用图标（exe 图标）
│   └── screenshot.jpg        # 界面截图
├── dist/
│   └── 本地HTML预览服务器.exe  # 打包好的单文件可执行程序
├── FRP/                      # 运行时自动创建，放置你自己的 frpc.exe（已被 .gitignore 忽略）
└── README.md
```

## 打包成 exe

使用 [PyInstaller](https://pyinstaller.org/) 打包（无需修改源码）：

```bat
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "本地HTML预览服务器" --icon assets/app.ico ^
  --distpath dist --workpath build/pyinstaller --specpath build serve_gui.py
```

打包产物输出到 `dist\本地HTML预览服务器.exe`。程序在 `onefile` 模式下会把可执行文件所在目录作为程序目录（`FRP` 文件夹、默认 `index.html` 都相对 exe 所在目录查找）。

## 常见问题

- **开启局域网访问后同网段设备打不开？** 首次监听 `0.0.0.0` 时 Windows 防火墙可能弹窗，请允许「专用网络」访问。
- **FRP 面板提示「未检测到 FRP 文件」？** 将 `frpc.exe` 放入程序目录（源码运行是 `serve_gui.py` 所在目录，exe 运行时是 exe 所在目录）下的 `FRP` 文件夹后重启本程序。
- **端口被占用？** 界面会提示端口不可用，更换端口即可；命令行版 `serve.py` 在默认端口被占用时会自动尝试后续 19 个端口。
- **FRP 连不上？** 查看「访问日志」中的 `[frpc]` 输出，检查令牌、FRP 服务商后台的隧道配置（本地地址应为 `127.0.0.1`、本地端口与界面中设置的端口一致）。
- **日志区太小？** 窗口高度会按内容自适应；也可以直接拖动窗口边缘放大。

## 说明

- 本项目仅用于本地开发与预览场景，请勿用于未授权的网络访问。
- 浏览器访问缓存已通过响应头禁用（`Cache-Control: no-store`），修改 HTML 后刷新即可看到最新内容。
