# hdd-deluxe-chs — Hidden & Dangerous Deluxe 简体中文汉化 & 布局/字体 hook（不改 exe）

> **下载 / Download**：编译好的全套组件（`HD-Deluxe-CHS-v4.zip` 及单独文件）见 [Releases](https://github.com/zrcaeiou/hdd-deluxe-chs/releases/latest)。
>
> **English summary** — A Simplified-Chinese localization for *Hidden & Dangerous Deluxe* (Steam Action Pack, `hde.exe` 1.51) that never modifies the exe.
> It switches the game to `language=Japan` (the engine's wide-text/Unicode path), ships `data.dta` with Chinese UTF-16 texts under `text\japan*`, rebuilds `sounds_japan.dta` from the English voice archive, and installs a proxy `bin\itabler2.dll` that inline-hooks the wide-text layout (font size scale, y-space 1920→1440, hit-test rects) and redirects `CreateFontA("MS Gothic")` to `SimHei` so all Chinese text uses one sans-serif (黑体) font.
> `tools/` contains the build/deploy scripts (`build.py`, `make_sounds_japan.py`, `deploy.py`, `rar4.py`), `src/zh/*.json` the translation tables, `hook/` the C/asm source of the proxy DLL.
> To build from source you need your own copy of the game (copy `data\data.dta` to `_orig/data.dta.orig`, `bin\itabler2.dll` to `_orig/itabler2.dll.orig`, `data\data.cnt` to `_orig/data.cnt.orig`), Python 3, and a 32-bit MinGW-w64 gcc. See the Chinese sections below for the full reverse-engineering notes.

游戏：Steam Action Pack (appid 703310) 里的 `Hidden and Dangerous\HD Deluxe`（hde.exe 1.51 Deluxe）。
原则：**不修改 exe**（hde.exe md5 保持 `385e0d401efe702cb396489da6a9cf48`）。

## 交付内容（当前已部署到游戏）

| 项 | 位置 / 值 |
|---|---|
| 新文本包 | `HD Deluxe\data\data.dta`（md5 `562f0962568cd5180386db7f66e70490`，由 `out\data.dta` 复制） |
| 语音包 | `HD Deluxe\data\sounds_japan.dta`（md5 `b9e5ec4f249ff5bcefdad3eca0c473c7`，由 `tools/make_sounds_japan.py` 从原 `sounds_english.dta` 重建：条目名 `sounds\english\*` → `sounds\japan\*`，OGG 数据仍是英文语音；原因见下「队友语音」） |
| 语言开关 | `HKCU\Software\Classes\VirtualStore\MACHINE\SOFTWARE\WOW6432Node\Lonely Cat Games\Hidden and Dangerous Deluxe\1.50\language = Japan`（非管理员运行游戏时 HKLM 写入被 UAC 虚拟化到这里；直接改 HKLM 需要管理员） |
| 缓存 | 删除 `data\data.cnt`（游戏启动时重建） |
| 布局 hook | `HD Deluxe\bin\itabler2.dll`（代理 DLL，md5 `2a56372e94b43e0085ef14aa7eba8476`，源码 `hook\proxy.c` + `hook\detour.S`）+ `bin\itabler2_orig.dll`（原 DLL 改名）+ `bin\itabler2.ini`（`scale=0.72 yscale=0.75 dy=-0.003 gy=1.3333334 font=SimHei fcharset=134 log=0 hook=1`） |
| 备份 | `_orig\data.dta.orig`、`_orig\data.cnt.orig`、`_orig\itabler2.dll.orig`（原始 data.dta / 缓存 / itabler2.dll） |

回滚：`python -I -X utf8 tools/deploy.py --restore`（恢复原 data.dta / itabler2.dll、删 sounds_japan.dta、删虚拟化 language 值与 hook 文件）。
重建 hook：`sh hook/build.sh`（用 `_dev/common/toolchain/mingw-i686`）。
重新部署：`python -I -X utf8 tools/build.py && python -I -X utf8 tools/deploy.py`。


## 从源码构建 / 部署（通用步骤）

1. 准备原始文件备份（只从你自己安装的游戏里拷）：
   - `HD Deluxe\data\data.dta` → `_orig/data.dta.orig`
   - `HD Deluxe\data\data.cnt` → `_orig/data.cnt.orig`
   - `HD Deluxe\bin\itabler2.dll` → `_orig/itabler2.dll.orig`
   （`_orig/sounds_english.dta.orig` 会在运行 `tools/make_sounds_japan.py` 时自动从游戏目录的 `sounds_english.dta` 备份生成）
2. 构建：
   - `sh hook/build.sh`（32 位 MinGW-w64 gcc；可用 `GCC=/path/to/i686-w64-mingw32-gcc` 指定）
   - `python -I -X utf8 tools/build.py` → `out/data.dta`
   - `python -I -X utf8 tools/make_sounds_japan.py` → `out/sounds_japan.dta`
3. 部署（先关游戏）：`python -I -X utf8 tools/deploy.py`；游戏目录默认 `D:\Games\Steam\steamapps\common\Hidden and Dangerous\HD Deluxe`，可用环境变量 `HDD_GAME_DIR` 覆盖。
4. 回滚：`python -I -X utf8 tools/deploy.py --restore`

## 原理（逆向结论）

- 文本全在 `data.dta`（RAR4，247 项全部 store/未压缩）的 `text\english*`、`text\japan*` 纯文本里：
  `ID "文本"`，`\` = 换行，`;` 注释。`common/gold` 在 base 目录，`gamemenu/missions` 有 `.0` 和 `.1` 两层。
- `OpenAllTexts`：`text\english\*`、`text\english.0\*` 以 ID 偏移 0 加载；`text\english.1\*` 以偏移 **1000000** 加载
  （Deluxe 新战役 Poland/Ardennes/Greece 的独立命名空间）。`language=japan` 时读 `text\japan*`。
- `C_all_texts::AddFile` 检测文件头 BOM `0xFEFF` → 走 `AddLinesW`（UTF-16LE），每条文本带 wide 标志；
  `IsWide(id)` 被菜单/简报/目标/地图等约 60 处调用。
- **注意**：`AddLinesW` 会**跳过第一行**（BOM 所在行）。生成的 UTF-16 文件必须以 `BOM + CRLF` 空行开头。
- wide 文本由 `C_wide_text`（WideText.obj）用 GDI 绘制：`CreateFontA(h, h/2, …, SHIFTJIS_CHARSET(0x80), "MS Gothic")`（>=0x100 的字符）
  + `TextOutW` 逐字画入 24bpp DIB 再上传纹理；`>=0x100` 字符按全角固定宽，任意汉字处可折行。
- 字体：不改 exe —— 本机 Windows FontLink（SystemLink）里 `MS Gothic` 已链接 `SIMSUN.TTC,SimSun`，
  GDI 会自动用 SimSun 回退绘制简体字（已用 ctypes 实测 14/20/28px 与游戏同参渲染）。
- **为什么必须把游戏切到 language=Japan（而不是改 text\english*）**：
  `MakeGameText/AddGameText`（Help.obj）、`TheEnd`、`ScrollText`、`Debriefing` 等 17 处代码检查语言全局 `0x4fa698 == 5`；
  语言≠5 时 `AddGameText` 按 8 位字符串拼接，导致「档案列表」等组合文本乱码（实测 `"zrcaeiou"   （简单）` 变 `械慨柿· † （简单）`）。
  切到 Japan 后这些路径全部走宽字符分支（官方日文版就是这条路线）。
- `language=Japan` 时 `DtaOpenAll` 要求 `data\sounds_japan.dta` 存在，否则弹错。
- **队友语音 / 简报语音（为什么不能直接复制 sounds_english.dta）**：游戏按语言目录名找语音——语言索引 5 时把
  `Sounds\%s`（hde.exe 0x4bbacf/0x4bbad7，%s=语言名表 0x4f5a8c[5]="japan"）加入声音搜索目录，语音名由
  `%svoices\%.2i_%.3s_%.1i`（0x4b5928）拼出，最终按 `sounds\%s\%s.ogg`（0x488c43）在 `sounds_japan.dta` 里查找。
  原 `sounds_english.dta` 的条目名是 `sounds\english\{briefing,speaks,voices}\*.ogg`，直接复制成 sounds_japan.dta 后
  查 `sounds\japan\voices\...` 找不到 → 队友语音/简报语音全静音（引擎内部记 `Missing voice %s`，0x4bb480）。
  修法：`tools/make_sounds_japan.py` 用 `tools/rar4.py` 解析原 `sounds_english.dta`（RAR4 store，359 项），
  把每个条目名改成 `sounds\japan\...`（改 RAR4 FILE_HEAD 的 NAME_SIZE/HEAD_SIZE/HEAD_CRC，数据不变）→ `out\sounds_japan.dta`。
  部署后删 `data\sounds_japan.cnt`，游戏启动时按新条目名重建索引（验证：重建的 cnt 里 356 条全是 `sounds\japan\...`）。

## 布局修正（v2，为什么需要 itabler2.dll 代理）

官方日文版（language=Japan 宽文本路径）有个固有缺陷：`C_wide_text` 把坐标按 **屏幕宽 1920** 归一化（`driver->vtbl+0xac` 取到的是宽），
而英文窄文本（`gamefont.png` 位图字体）按 **1920×1440（4:3）** 归一化——导致宽文本 y 坐标被放大 1920/1440=1.333 倍：
菜单项整体下移（文字落在触发区下面）、行距变大、列表溢出面板；同时宽文本字号 `em = sz*0.8*1920` 比英文 em 大 25%。
（官方日文原版同样如此，见 `out/jp_orig_a.png`、`out/jp_controls.png`、`out/jp_team.png`。）

不改 exe 的修法：用 `itabler2.dll` 代理（hde.exe 启动时静态导入它，仅 1 个导出 `_CreateTable@0`，转发到改名后的 `itabler2_orig.dll`），
DllMain 里对 hde.exe 打两处 inline hook：
- `C_poly_text::CreateText` @ VA `0x48d280`（前 7 字节 `83 EC 50 8A 44 24 6C`）：wide 调用（arg7 非 0）时
  `sz *= scale(0.80)`、`y = y*yscale(0.75) + dy`；
- `C_wide_text::SetPos` @ VA `0x4908b0`（前 8 字节 `56 8B 71 08 8B 44 24 08`）：菜单高亮/激活时直接调它设坐标，
  同样做 `y = y*yscale + dy`（否则选中项会跳回原位、与下一项重叠）。
`scale=0.80` 让中文 em≈49px 与英文 em 对齐；`yscale=0.75` 让菜单/列表/属性标签/简报与英文原版位置一致。
配置在 `bin\itabler2.ini`（无需重编译即可调）；`log=1` 时把 CreateText 参数写到 `out\hook_log.txt`（调试用）。
验证：`out/k80y75b_menu.png`、`out/k80_profile.png`、`out/k80_options.png`、`out/k80_controls.png`、
`out/k80_mission.png`、`out/k80_team.png`、`out/k80_teams.png`、`out/k80_equip.png`、`out/k80_brief.png`、`out/final_menu_v2.png`。

## v3 修正（字号再调小 + 悬停热点对齐）

v2 的问题：鼠标停在「选项」文字上却高亮「退出」——文字与触发区仍错位，且字号偏大。
原因（逆向 `C_wide_text::GetExtent` @ `0x490950` 与 `C_menu_base::UpdateMouseMovement` @ `0x460fe0`）：
- 菜单触发区（控件矩形）由 `C_menu_control_text::UpdateExtent`(0x45dc50) → `C_text::GetExtent`(0x48c6f0) →
  `C_wide_text::GetExtent`(0x490950) 从文本自身的包围盒填出：`x0=inner+0x1c, y0=inner+0x20, x1=x0+inner+4, y1=y0+inner+8`；
  `inner+0x20 = y − 0.81*sz*0.8`，`inner+8 = 行数*sz*0.8`。
- 鼠标命中测试把鼠标坐标按 **1440** 归一化后与控件矩形比较（即鼠标空间 = 文本归一化坐标 × 0.75 换算成像素）。
  v2 的 CreateText hook 把 y 乘了 0.75，文字像素位置对了（1440*y），但矩形也用同一 y 计算 → 矩形像素位置变成 1080*y，
  比文字整体偏上约一行 → 悬停命中上一行/错位。
- v3 修法：`0x490950` 改为**整函数替换**（`_detour_ge` 直接 `ret 0x10`，不用 trampoline），
  输出改为 `*a1=x0, *a2=y0*gy, *a3=x0+w, *a4=(y0+h)*gy`，`gy=1/yscale=1.3333`（ini 的 `gy=`，0=自动）。
  矩形像素范围变为 `[1440y − 0.648*sz'*1920, +0.8*sz'*1920]`，与文字实际绘制的 em 框一致。
  `SetPos` hook 仍把 pos 与矩形同步平移（delta 同量，乘 4/3 后与文字移动量一致），高亮/激活后仍对齐。
- 字号：`scale` 0.80 → **0.72**（主菜单 em 49px→44px，中文墨迹高约 35px，与英文位图字体 33~36px 相当）。
- 对齐英文原版（`out/en_menu.png` 文字行 139–171 / 196–231 / 253–288 / 312–346，中心 155 / 213.5 / 270.5 / 329）：
  加 `dy=-0.003`（−5.8px）后中文行 138–172 / 196–230 / 253–289 / 315–345 / 368–404 / ~407–467，中心 155 / 213 / 271 / ~330 / 386 / ~448。
  注：dy 是固定像素偏移，按主菜单字号（sz=0.04）对齐；其它字号屏幕会有 ±3px 的差异（若需精确可改成随 sz 变化）。
- 验证：`out/t7.png` 主菜单（scale 0.72 + dy −0.003）、`out/ht2_sheet.png` 六行逐行悬停（光标在 155/213/271/330/386/444，
  分别高亮 开始游戏(active)/网络游戏/游玩附加任务/选项/制作名单/退出）、`out/ht2_opt.png` 选项页悬停（游戏选项/视频/声音均命中）、
  `out/nav_opt1.png` 选项页、`out/nav_ctrl.png` 控制页、`out/nav_camp.png` 战役选择。
- 调试注意：期间临时加的 `C_text::GetExtent`/`UpdateExtent` 诊断 hook 曾因 frame 偏移写错（把 arg2 当 ecx）崩溃，已全部移除；
  现在 `_detour_ge` 用 `frame-8` 取 pushal 保存的 ecx、`frame+4..+0x10` 取 4 个指针参数。


## v4 字体统一黑体（SimHei）

v3 时中文有「两种字体」混排：菜单/界面一部分是宋体、一部分是黑体。
原因：hde.exe 的宽文本管线（`C_wide_text` 字形渲染 0x4900e0 附近）只用 `CreateFontA(h, h/2, 0,0, weight, 0,0,0, charset, 0,0,0, 1, "MS Gothic")` 建字：
- 字符码 >= 0x100 用 `wt=400, charset=0x80(SHIFTJIS)`；ASCII 用 `wt=100, charset=0`（实测同 `h` 下两者渲染一致）；
- GDI 先看 MS Gothic 自身（日文字体，ゴシック体=黑体感）有无该字：包含的字符（JIS 字，如 主/要/目/的…）直接用 **MS Gothic 的黑体字形**；
  简体外字符（这/说/战/机…）JIS 没有 → 走 FontLink `MS Gothic = MINGLIU.TTC,MingLiU | SIMSUN.TTC,SimSun | …` → 落到 **MingLiU/SimSun（宋体）**。
  于是同一界面里黑体、宋体混排（用 ctypes 渲染 `CreateFontA(h,h/2,…,400,0x80,"MS Gothic")` 与游戏截图逐像素比对确认：游戏 HUD 标题「目」与 MS Gothic(0x80) 渲染 IoU 0.92，与 SimHei/SimSun 只有 0.35/0.39）。
- 修法：在 itabler2.dll 里对 hde.exe 的 IAT 槽 `0x4e7024`（GDI32!CreateFontA）做替换（`my_CreateFontA`），face 为 `"MS Gothic"` 时改成 ini 的 `font=`（**SimHei**）且 `charset=fcharset=`（**134** GB2312）。
  SimHei（中易黑体）所有汉字只有一种字形 → 全界面统一黑体。ini 里 `font=` 留空则不替换。
- 调试：`log=1` 时 hook 日志（out\hook_log.txt）会写 `CF h= w= wt= cs= face=`（CreateFontA 参数）、`TOW face=… text=XXXX`（TextOutW 实际选中的字体名）、以及 CreateText/SetPos 行。
- 验证（hook md5 `2a56372e94b43e0085ef14aa7eba8476`）：主菜单、选项页、控制页截图均为统一黑体、行位与英文原版对齐（截图 sh_menu.png / sh_opt.png / sh_ctrl.png 已清理，仅记录）。

## 翻译

- 译文源文件：`src\zh\*.json`（`{id: 中文}`），按层分开：
  `common.json`（UI/按键，216 条）、`gold.json`（52）、`gamemenu_0.json`（原版战役/士兵/物品）、`gamemenu_1.json`（Deluxe）、
  `missions_0.json`（266）、`missions_1.json`（115）。
- 条目统计：6 个文本文件共 1110 条；未译 139 条，全部是空串、单字符按键名（A-Z/0-9/标点/Tab/Shift…）、40 个士兵英文名、1 个空格占位。
- `credits.txt` 保持原英文（日文原版也未译）。
- 校验：`python -I -X utf8 tools/build.py --check` 打印每文件缺译 ID。
- 构建时校验：文本内禁止 ASCII 双引号、`//`、控制字符；回读校验 + 未改动成员字节一致。

## 工具

- `tools/rar4.py` — RAR4 store 解析/重建（无 WinRAR 依赖；`identity rebuild == 原文件`）。
- `tools/build.py` — 读 `_orig/data.dta.orig` 的 english 文件作模板，写 `text\japan*`（UTF-16LE+BOM+首空行），重建 `out\data.dta`。
- `tools/deploy.py` — 备份/部署/回滚（见上）。
- `tools/mouse.py`、`tools/screenshot.ps1` — 测试用（游戏内鼠标是 raw-input 相对指针；键盘 Enter/方向键可靠，鼠标左键注入不稳）。

## 已验证（截图在 `out\`）

- `final_profile.png` 选择玩家档案：`"zrcaeiou"   （简单）`、`< 新建档案 >`、`（按 Del 删除档案）`
- `chs20.png` 主菜单：开始游戏 / 网络游戏 / 游玩附加任务 / 选项 / 制作名单 / 退出
- `chs25.png` 选项：控制 / 游戏选项 / 视频 / 声音
- `chs26.png` 控制：按键名中文（方向键左、空格、C，Ctrl…）；布局溢出与官方日文原版一致（`jp_controls.png` 对照）
- `chs13.png` 战役选择：意大利 / 战役简介自动折行
- `chs17.png` 任务选择：阿达河 / 任务简介
- `v1_team.png` / `v1_team3.png` 小队设置：选择/参战/士兵、列兵、士兵简介、属性条；标签位置与官方日文原版一致（`jp_team.png`）
- `v1_brief1.png` / `v1_brief3.png` 简报：地图目标文字、长句自动折行

## 已知问题 / 待办（v3）

1. ~~小队设置底部 `???`+小人~~：v2 实测悬停按钮正常显示「自动配置」等提示（`k80_teams.png`），v1 的 `???` 是当时 hover 到另一控件（提示文本缺失）所致，未再复现。
2. 士兵姓名仍为英文（`John Whintson` 等）；日文版是片假名转写，后续可音译。
3. 宽文本布局沿用官方日文版：主菜单/控制列表/属性标签有溢出现象（日文原版同样溢出），如需美观可后续调整措辞或行宽。
4. 未进游戏内（任务中 HUD/目标/地图）实测；未测附加任务（Play Add-on / 1000000 层）、制作名单、通关字幕。
5. 部分组合文本（档案名、按键名等）由引擎 `MakeGameText` 处理，仅 language=Japan 时正确；若 Steam 以管理员运行会绕过 VirtualStore → 回到英文原版。
