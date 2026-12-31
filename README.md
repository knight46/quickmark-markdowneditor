# Quickmark

[中文](#中文) · [macOS 安装与配置](#macos-安装与配置) · [English](#english) · [macOS setup](#macos-setup)

## 中文

Quickmark 是一个用 Python 和 PySide6 编写的桌面 Markdown 编辑器，适合写笔记、说明文档和技术文章。默认使用单栏即时编辑。光标所在的段落显示 Markdown 源码，移开后会原地渲染。文档以普通 UTF-8 Markdown 文件保存。

### Windows 便携版

从 [GitHub Releases](https://github.com/knight46/quickmark-markdowneditor/releases/latest) 下载 `Quickmark-*-windows-x64.zip`，完整解压后双击 `Quickmark.exe` 即可运行，无需安装 Python 或 uv。用 `Ctrl+O` 打开 `.md`，也可以把文件拖到 `Quickmark.exe` 上。如需双击 `.md` 直接打开，可在 Windows 的「打开方式」中选择该 EXE。

### macOS 安装与配置

#### 1. 选择安装包

打开苹果菜单  →「关于本机」，确认系统为 **macOS 14 Sonoma 或更高版本**，再查看芯片或处理器。前往 [GitHub Releases](https://github.com/knight46/quickmark-markdowneditor/releases/latest) 的 **Assets**，下载对应的 ZIP 和同名的 `.zip.sha256` 文件。应用已经包含 Python 和 Qt。

| 关于本机 | 选择的文件 |
| --- | --- |
| 芯片为 Apple M 系列 | `Quickmark-版本号-macos-arm64.zip` |
| 处理器为 Intel | `Quickmark-版本号-macos-x86_64.zip` |

#### 2. 验证并安装

在「终端」中校验下载的文件。下面以 Apple Silicon 版为例，Intel 用户把 `arm64` 改为 `x86_64`。如果版本不同，按下载的文件名修改第一行。

```sh
zip="Quickmark-0.2.0-macos-arm64.zip"
cd "$HOME/Downloads"
shasum -a 256 -c "$zip.sha256"
```

1. 看到 `OK` 后，在访达中双击 ZIP，打开解压出的 `Quickmark` 文件夹，把 **Quickmark.app** 拖到「应用程序」。校验失败时请停止安装并重新下载。
2. 在「应用程序」中双击 Quickmark。当前构建使用本地临时签名，未使用 Apple Developer ID 签名，也未经 Apple 公证。若系统提示无法验证开发者，请先阅读 [Apple 的安全说明](https://support.apple.com/zh-cn/102445)。仅在确认来源可信且校验通过后，才考虑在「系统设置 → 隐私与安全性」中为此应用选择「仍要打开」。若系统提示应用已损坏或包含恶意软件，请勿继续。
3. 按 `⌘O` 打开文档，或把 `.md` 拖到应用图标上。要把它设为[默认打开方式](https://support.apple.com/zh-cn/guide/mac-help/mh35597/mac)，在访达中选中一个 `.md` 文件，按 `⌘I`，展开「打开方式」，选择 Quickmark，再点「全部更改」。

#### 3. 在终端使用应用

不需要额外配置就能通过系统命令打开已有文件。路径含空格时请保留引号。

```sh
open -a Quickmark
open -a Quickmark "$HOME/Documents/会议 记录.md"
```

如果希望在任意目录直接输入 `quickmark`，先用 `command -v quickmark` 检查是否已有同名命令。如果没有，且应用装在 `/Applications`，在默认的 zsh 中执行一次以下命令。

```sh
mkdir -p "$HOME/.local/bin"
ln -s "/Applications/Quickmark.app/Contents/MacOS/Quickmark" "$HOME/.local/bin/quickmark"
grep -qxF 'export PATH="$HOME/.local/bin:$PATH"' ~/.zshrc 2>/dev/null || echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
export PATH="$HOME/.local/bin:$PATH"
quickmark --help
```

下面的命令可分别用于启动、打开已有文档和直接导出 PDF。直接启动的终端会等到窗口关闭。需要立即返回终端时可以用上面的 `open -a`。

```sh
quickmark
quickmark "会议 记录.md"
quickmark --export-pdf "会议 记录.pdf" "会议 记录.md"
```

#### 4. 快捷键、更新与排错

- 用 `⌘S` 保存，`⌘⇧S` 另存为，`⌘F` 查找，`⌘V` 粘贴图片，`⌘Z` 撤销，`⌘⇧Z` 重做。`⌘↑` 和 `⌘↓` 跳到文档首尾，`⌘⇧C` 插入行内代码，`⌘⌥1` 到 `⌘⌥4` 切换视图。
- 更新时保存文档并按 `⌘Q` 退出，校验新版本后替换「应用程序」内的 Quickmark.app。安装位置不变时，终端命令可以继续使用。
- 若找不到命令，请检查 `ls -l "$HOME/.local/bin/quickmark"` 是否指向实际应用路径，重新打开终端并运行 `command -v quickmark`。若提示处理器类型不匹配，请重新核对芯片和安装包。

#### 5. 从源码运行（可选）

需要改代码时可选择源码安装。先运行 `git --version`，若没有 Git，运行 `xcode-select --install` 并等待安装完成。已安装 Homebrew 的用户可运行 `brew install uv`，其他用户可按 [uv 官方指南](https://docs.astral.sh/uv/getting-started/installation/) 安装。重新打开终端后执行以下命令。

```sh
git clone https://github.com/knight46/quickmark-markdowneditor.git
cd quickmark-markdowneditor
uv python install 3.13
uv sync --frozen --python 3.13
uv run --frozen quickmark
```

如需在 Mac 上自行构建当前芯片对应的 ZIP，在仓库根目录运行 `uv run --frozen --with pyinstaller==6.22.3 python packaging/build_portable.py`，产物位于 `dist/`。若要把源码版装成全局命令，请使用下方的 `uv tool install` 方式，避免同时创建第 3 步中的同名链接。

### 功能

- 即时编辑、全文源码、分栏预览和只读阅读四种视图。
- 标题、嵌套列表、引用、表格、任务列表、删除线、链接和代码高亮。常用静态 HTML 也可以渲染，脚本、事件属性和 iframe 会被过滤。
- 可点击的文档大纲和自动目录。单独写一行 `[toc]` 会生成随标题更新的目录。
- `Ctrl+F` 查找整篇 Markdown，定位到命中段落。`Enter` 和 `Shift+Enter` 可向前或向后循环查找。
- LaTeX 行内公式和公式块，以及带中文标签的 Mermaid 流程图。
- 粘贴截图、图片文件和图片网址。粘贴的本地图片保存到文档旁边的 `assets` 目录，另存为时会一并复制。
- A4 PDF 和独立 HTML 导出，包含当前编辑内容、目录、公式、图表和可读取的图片。
- 独立的本地恢复草稿，包含未命名文档中粘贴的图片。异常退出后重新打开应用即可选择恢复，也可在「文件 → 恢复草稿」中处理。

### 下载与安装

从源码安装需要 Git、Python 3.10 或更新版本，以及图形桌面环境。以下命令使用 Python 3.13。可以从 [Python 官网](https://www.python.org/downloads/) 下载安装包，也可以用 `uv python install 3.13` 下载独立的 Python 环境。

已验证 Windows x64 和 Ubuntu x64（WSL）上的安装与启动。仓库锁定的 Qt 版本需要 macOS 14 或更新版本，Linux 需要 glibc 2.34 或更新版本。Mac 用户可直接参阅[安装与配置](#macos-安装与配置)。

```sh
git clone https://github.com/knight46/quickmark-markdowneditor.git
cd quickmark-markdowneditor
```

安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)。Windows PowerShell 可使用 `winget install --id astral-sh.uv -e`。macOS 使用 Homebrew 时可运行 `brew install uv`。Linux 或未使用 Homebrew 的 macOS 可使用 uv 官方安装页的 Unix 安装命令 `curl -LsSf https://astral.sh/uv/install.sh | sh`。安装后重新打开终端。

从仓库目录直接启动，或在启动时打开文件。

```sh
uv python install 3.13
uv run --python 3.13 quickmark
uv run --python 3.13 quickmark "notes.md"
```

### 从任意目录使用 `quickmark`

在 Windows 的 PowerShell，或 Linux 和 macOS 的 Bash、Zsh 中，进入仓库目录执行以下命令。`uv` 会为应用建立独立环境，并把启动命令加入用户的命令搜索路径。

```sh
uv tool install --python 3.13 --editable .
uv tool update-shell
```

重新打开终端后，可以从任意目录运行。相对文件路径以终端当前目录为基准，包含空格的路径请加引号。

```sh
quickmark
quickmark "meeting notes.md"
quickmark --help
```

如果终端仍找不到命令，执行 `uv tool dir --bin` 查看启动器目录，再把它加入用户 `PATH`。Windows 可在「环境变量」中编辑用户 `Path`，Linux 和 macOS 可在 `~/.bashrc` 或 `~/.zshrc` 中配置。Linux 若提示缺少 Qt 的 `xcb` 组件，请按发行版安装相应的 [Qt 系统依赖](https://doc.qt.io/qt-6/linux-requirements.html)。

更新时回到仓库目录运行 `git pull --ff-only`。如果依赖有变化，运行 `uv tool install --python 3.13 --reinstall --editable .`。可编辑安装指向当前克隆目录，移动仓库后需从新目录重新安装。

### 操作指南

1. 用 `quickmark "笔记.md"` 打开文档，或在「文件」菜单新建和打开。点击已渲染的段落可编辑 Markdown；移开光标后，段落会重新渲染。
2. 点击左侧大纲或正文中的目录可跳到标题。输入 `[toc]` 后按 Enter，或选择「插入 → 目录」。行内公式用 `$E=mc^2$`，公式块用 `$$` 包围。将代码围栏的语言写成 `mermaid`，或从「插入」菜单添加流程图示例。
3. 使用 `Ctrl+V` 粘贴图片，右键已渲染的图片可以复制。保留文档旁的 `assets` 目录，以便在其他位置打开 Markdown 时找到图片。
4. 从「文件 → 导出为」选择 PDF 或 HTML。导出会包含当前未保存的改动；在线图片加载完成后可随文档导出。

恢复草稿保存在用户应用数据目录，和原 Markdown 文件分开。编辑时通常每 0.5 秒写入一次恢复草稿，粘贴本地图片后立即写入。保存或明确丢弃文档时会清理草稿。如果原文件在两次启动之间已变化，恢复内容会以未命名文档打开。

| 操作 | 快捷键 |
| --- | --- |
| 新建 / 打开 / 保存 / 另存为 | `Ctrl+N` / `Ctrl+O` / `Ctrl+S` / `Ctrl+Shift+S` |
| 粗体 / 斜体 / 链接 | `Ctrl+B` / `Ctrl+I` / `Ctrl+K` |
| 一至六级标题 | `Ctrl+1` 到 `Ctrl+6` |
| 撤销 / 重做 | `Ctrl+Z` / `Ctrl+Y` 或 `Ctrl+Shift+Z` |
| 查找 | `Ctrl+F` |
| 行内代码 / 代码块 / 公式块 | `` Ctrl+` `` / `Ctrl+Shift+K` / `Ctrl+Shift+M` |
| 源码 / 分栏 / 阅读 / 即时编辑 | `Ctrl+Alt+1` / `Ctrl+Alt+2` / `Ctrl+Alt+3` / `Ctrl+Alt+4` |
| 显示或隐藏大纲 | `Ctrl+Shift+O` |

快捷键按 Windows 和 Linux 记法列出，macOS 请以应用菜单显示为准。即时编辑时，普通段落中按 Enter 新建段落，`Shift+Enter` 段内换行；列表项末尾按 Enter 续写，在空列表项按 Enter 结束列表。打开渲染后的普通链接时，按住菜单快捷键所用的修饰键再点击。

### 许可证

Quickmark 采用 [MIT 许可证](LICENSE)。分发本软件的副本或实质性部分时，须保留版权声明和许可声明。

## English

Quickmark is a desktop Markdown editor built with Python and PySide6 for notes, documentation, and technical writing. Its default single-column view shows Markdown source in the paragraph you are editing and renders it in place when you move away. Documents are saved as plain UTF-8 Markdown files.

### Windows portable build

Download `Quickmark-*-windows-x64.zip` from [GitHub Releases](https://github.com/knight46/quickmark-markdowneditor/releases/latest). Extract the full archive and double-click `Quickmark.exe`. Python and uv are unnecessary. Press `Ctrl+O` to open a `.md` file or drop it onto `Quickmark.exe`. To open Markdown files by double-clicking them, select the executable in the Windows **Open with** dialog.

### macOS setup

#### 1. Choose the right download

Open the Apple menu  → **About This Mac**. Check that you have **macOS 14 Sonoma or later** and look for the chip or processor. Under **Assets** on [GitHub Releases](https://github.com/knight46/quickmark-markdowneditor/releases/latest), download the matching ZIP and its `.zip.sha256` file. The app includes Python and Qt.

| About This Mac | Download |
| --- | --- |
| Apple M-series chip | `Quickmark-VERSION-macos-arm64.zip` |
| Intel processor | `Quickmark-VERSION-macos-x86_64.zip` |

#### 2. Verify and install

Open Terminal and check the download. This example uses Apple Silicon. For Intel, replace `arm64` with `x86_64`. Adjust the version on the first line to match your download.

```sh
zip="Quickmark-0.2.0-macos-arm64.zip"
cd "$HOME/Downloads"
shasum -a 256 -c "$zip.sha256"
```

1. When you see `OK`, double-click the ZIP in Finder, open the extracted `Quickmark` folder and drag **Quickmark.app** to **Applications**. If verification fails, stop and download the files again.
2. Open Quickmark from Applications. The app has an ad hoc signature. It has no Apple Developer ID signature or Apple notarization. If macOS cannot verify the developer, read [Apple’s security guidance](https://support.apple.com/en-us/102445). Only consider **System Settings → Privacy & Security → Open Anyway** if you trust the source and the checksum matches. Stop if macOS reports damage or malware.
3. Press `⌘O` or drop a Markdown document onto the app icon. To [change the default app](https://support.apple.com/guide/mac-help/choose-an-app-to-open-a-file-mh35597/mac), select a `.md` file in Finder, press `⌘I`, expand **Open with**, choose Quickmark and click **Change All**.

#### 3. Launch from Terminal

The built-in `open` command works immediately. Use an existing file and quote paths that contain spaces.

```sh
open -a Quickmark
open -a Quickmark "$HOME/Documents/Meeting notes.md"
```

For a shorter command, first run `command -v quickmark` to check for an existing launcher. If there is none and you installed the app in `/Applications`, run the following once in the default zsh shell.

```sh
mkdir -p "$HOME/.local/bin"
ln -s "/Applications/Quickmark.app/Contents/MacOS/Quickmark" "$HOME/.local/bin/quickmark"
grep -qxF 'export PATH="$HOME/.local/bin:$PATH"' ~/.zshrc 2>/dev/null || echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
export PATH="$HOME/.local/bin:$PATH"
quickmark --help
```

Use these commands separately to start the editor, open an existing document or export a PDF. The launcher waits for the window to close. Use `open -a` above to return to your shell immediately.

```sh
quickmark
quickmark "Meeting notes.md"
quickmark --export-pdf "Meeting notes.pdf" "Meeting notes.md"
```

#### 4. Shortcuts, updates and troubleshooting

- Press `⌘S` to save, `⌘⇧S` to save as, `⌘F` to find, `⌘V` to paste an image, `⌘Z` to undo and `⌘⇧Z` to redo. Use `⌘↑` and `⌘↓` for the start and end of the document, `⌘⇧C` for inline code and `⌘⌥1` through `⌘⌥4` to switch views.
- To update, save your work, quit with `⌘Q`, verify the new download and replace Quickmark.app in Applications. The link continues to work if the installation path stays the same.
- If the shell cannot find the command, check the target with `ls -l "$HOME/.local/bin/quickmark"`. Reopen Terminal and run `command -v quickmark`. For a CPU type error, check that you downloaded the correct build for your chip.

#### 5. Run from source (optional)

For development, check `git --version` first. If Git is missing, run `xcode-select --install` and wait for installation to finish. Install uv with `brew install uv` if you have Homebrew, or follow the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/). Open a new terminal and run the following commands.

```sh
git clone https://github.com/knight46/quickmark-markdowneditor.git
cd quickmark-markdowneditor
uv python install 3.13
uv sync --frozen --python 3.13
uv run --frozen quickmark
```

To build a ZIP for your Mac’s architecture, run `uv run --frozen --with pyinstaller==6.22.3 python packaging/build_portable.py` from the repository root. Look in `dist/` for the result. To install a global command from source, use the `uv tool install` instructions below and skip the symbolic link in step 3.

### Features

- Four views for live editing, full source, split preview, and reading.
- Headings, nested lists, quotes, tables, task lists, strikethrough, links, and highlighted code. Common static HTML is rendered, with scripts, event handlers, and iframes filtered out.
- A clickable document outline and an automatic table of contents. Put `[toc]` on its own line to generate a contents list that follows the document's headings.
- Find across the entire Markdown document with `Ctrl+F` and jump to the matching paragraph. `Enter` and `Shift+Enter` cycle through results.
- Inline and display LaTeX math, plus Mermaid flowcharts with Chinese labels.
- Paste screenshots, image files, or image URLs. Pasted local images are stored in an `assets` folder next to the document and copied when saving to a new location.
- Export the current document to A4 PDF or standalone HTML, including the contents list, equations, diagrams, and available images.
- Local crash-recovery drafts include pasted images in untitled documents. Reopen Quickmark after a crash, or choose File (`文件`) → Recover Draft (`恢复草稿`).

### Download and install

Installing from source requires Git, Python 3.10 or later, and a graphical desktop. The commands below use Python 3.13. Download Python from [Python.org](https://www.python.org/downloads/) or use `uv python install 3.13` to let uv manage the interpreter.

Installation and startup were verified on Windows x64 and Ubuntu x64 under WSL. The locked Qt version requires macOS 14 or later or, on Linux, glibc 2.34 or later. Mac users can follow the [macOS setup guide](#macos-setup).

```sh
git clone https://github.com/knight46/quickmark-markdowneditor.git
cd quickmark-markdowneditor
```

Install [uv](https://docs.astral.sh/uv/getting-started/installation/). In Windows PowerShell, use `winget install --id astral-sh.uv -e`. On macOS with Homebrew, use `brew install uv`. On Linux or macOS without Homebrew, use the Unix command from the official uv installation page, `curl -LsSf https://astral.sh/uv/install.sh | sh`. Open a new terminal after installation.

Run the app from the checkout, with an optional file to open.

```sh
uv python install 3.13
uv run --python 3.13 quickmark
uv run --python 3.13 quickmark "notes.md"
```

### Run `quickmark` from any directory

Run these commands from the checkout in PowerShell on Windows or in Bash or Zsh on Linux and macOS. uv installs the app into an isolated environment and adds its launcher directory to your user command search path.

```sh
uv tool install --python 3.13 --editable .
uv tool update-shell
```

Open a new terminal. Relative file paths are resolved from the terminal's current directory. Quote paths that contain spaces.

```sh
quickmark
quickmark "meeting notes.md"
quickmark --help
```

If the command is still unavailable, run `uv tool dir --bin` to find the launcher directory and add it to your user `PATH`. On Windows, edit the user `Path` in Environment Variables. On Linux or macOS, configure `~/.bashrc` or `~/.zshrc`. If Qt reports a missing `xcb` component on Linux, install the relevant [Qt system libraries](https://doc.qt.io/qt-6/linux-requirements.html) for your distribution.

To update, run `git pull --ff-only` from the checkout. If dependencies have changed, run `uv tool install --python 3.13 --reinstall --editable .`. An editable install points to the checkout, so reinstall from the new location if you move it.

### User guide

1. Open a document with `quickmark "notes.md"` or use the File (`文件`) menu. Click a rendered paragraph to edit its Markdown. It renders again when the cursor leaves.
2. Use the outline or an in-document contents entry to jump to a heading. Type `[toc]` on its own line and press Enter, or choose Insert (`插入`) → Table of contents (`目录`). Use `$E=mc^2$` for inline math, `$$` delimiters for display math, and a `mermaid` code fence for a flowchart.
3. Paste images with `Ctrl+V` or right-click a rendered image to copy it. Keep the `assets` folder next to the Markdown file when moving the document.
4. Choose File (`文件`) → Export As (`导出为`) → PDF or HTML. The export includes unsaved edits and online images that have finished loading.

Recovery drafts are stored separately from the original documents in your user application-data directory. Quickmark checkpoints about every half second during editing and immediately after pasting local images. Saving or explicitly discarding a document removes its draft. If the original file changed between sessions, Quickmark restores the draft as an untitled document.

| Action | Shortcut |
| --- | --- |
| New / Open / Save / Save As | `Ctrl+N` / `Ctrl+O` / `Ctrl+S` / `Ctrl+Shift+S` |
| Bold / Italic / Link | `Ctrl+B` / `Ctrl+I` / `Ctrl+K` |
| Heading levels 1–6 | `Ctrl+1` through `Ctrl+6` |
| Undo / Redo | `Ctrl+Z` / `Ctrl+Y` or `Ctrl+Shift+Z` |
| Find | `Ctrl+F` |
| Inline code / Code block / Math block | `` Ctrl+` `` / `Ctrl+Shift+K` / `Ctrl+Shift+M` |
| Source / Split / Read / Live editing | `Ctrl+Alt+1` / `Ctrl+Alt+2` / `Ctrl+Alt+3` / `Ctrl+Alt+4` |
| Toggle the outline | `Ctrl+Shift+O` |

Shortcuts use Windows and Linux notation. On macOS, use the keys shown in the app menus. In live editing, Enter starts a new paragraph and `Shift+Enter` inserts a line break. Enter continues a list item, and pressing it on an empty item ends the list. To open a regular rendered link, hold the modifier used in menu shortcuts while clicking it.

### License

Quickmark is released under the [MIT License](LICENSE). Keep the copyright and permission notices in any copy or substantial portion of the software you distribute.
