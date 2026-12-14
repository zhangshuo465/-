# Melo · 开源安卓音乐播放器（Python）

用 Python + [Kivy](https://kivy.org) 写的安卓本地音乐播放器，通过
[buildozer](https://buildozer.readthedocs.io) 打包成 APK。播放调用安卓原生的
`MediaPlayer`（经 pyjnius），曲库直接读取系统 `MediaStore`，因此元数据和封面都与其他
播放器一致。

功能：搜索、随机播放、三种循环模式（关 / 全部 / 单曲）、封面缓存、记住上次的模式、
用 `RecycleView` 保证几千首歌也不卡；同一套代码也能在桌面上跑（开发调试用）。

## 功能

- **读系统曲库**：不需要手动选文件夹，自动列出手机里的音频。
- **即时搜索**：标题 / 艺术家 / 专辑，大小写不敏感，多个关键词按 AND 匹配。
- **播放队列**：随机、循环关 / 全部 / 单曲；自动下一首与手动切歌语义区分正确。
- **封面**：走系统 album art 提供者，落盘缓存。
- **状态持久化**：随机与循环模式存在 JSON 里，原子写入，重启后恢复。
- **桌面可运行**：`python main.py` 即可调试界面（桌面后端基于 `SoundLoader`）。

## 桌面运行

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install kivy
python main.py
```

桌面版会扫描 `~/Music` 和 `./music`。桌面后端仅用于开发：不支持拖动进度条，
格式支持取决于 SDL_mixer。

## 打包 APK

```bash
pip install buildozer cython
buildozer -v android debug
```

产物在 `bin/` 下，用 `adb install -r bin/*.apk` 安装。首次构建会下载 Android
SDK/NDK，耗时较久；建议在 Linux 或 WSL2 下构建（buildozer 不能原生跑在 Windows 上）。

Android 13+ 申请 `READ_MEDIA_AUDIO`，旧版本申请 `READ_EXTERNAL_STORAGE`，均已在
`buildozer.spec` 里声明。

## 目录结构

```
main.py                入口（buildozer 要求放在根目录）
melo/
  app.py               应用主类：界面装配、播放调度
  core/
    models.py          Track 数据类、时长格式化
    queue.py           队列：游标、随机、循环、删除
    library.py         Android 走 MediaStore，桌面走目录遍历
    player.py          AndroidPlayer（pyjnius）/ KivyPlayer / SilentPlayer
    artwork.py         封面查找与缓存
    env.py             平台判断（无第三方依赖）
  storage/store.py     原子写入的 JSON 状态文件
  ui/
    screens.py         控件与 KV 布局
    theme.py           配色
tests/                 纯 Python 单元测试，不需要 Kivy
buildozer.spec         APK 构建配置
```

设计约束：`melo/core` 必须是纯 Python，Kivy 与 pyjnius 只在真正用到它们的函数内部
惰性导入，这样单元测试在任何机器上都能秒跑。

## 测试

```bash
python -m unittest discover -s tests -t . -v
```

58 个测试覆盖队列语义（随机、环绕、单曲循环、删除正在播放的歌）、曲库扫描、文件名解析、
搜索、播放器状态机、JSON 原子存储。CI 在 Linux/Windows × Python 3.9/3.12 上运行。

## 现状与已知限制

- 核心逻辑有单元测试；界面靠真机手工验证，本仓库未做过机型矩阵测试，首个 APK 请当作
  预发布版。
- 还没有 `MediaSession` / 通知栏 / 锁屏控制，也没有前台服务；后台被系统回收时播放会停。
- 桌面后端不支持 seek，只算开发工具。
- 暂无歌单编辑、标签编辑、联网功能。

## 路线图

- [ ] 前台播放服务 + 通知栏控制
- [ ] 蓝牙 / 耳机按键
- [ ] 歌单与收藏持久化
- [ ] 定时关闭
- [ ] 专辑 / 艺术家网格视图

## 许可证

MIT，见 [LICENSE](LICENSE)。
