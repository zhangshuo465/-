# 三条拿到 APK 的路（按省事程度排序）

项目是纯 Python + Kivy，安卓上跑不了源码，必须打包成 APK。打包工具
python-for-android 依赖 Linux（它调用的 NDK 工具链是 Linux 二进制），所以 Windows
上不能直接构建。下面三条路任选一条。

## 路 1：GitHub Actions（推荐，无需管理员权限，约 30 分钟）

1. 装 [Git for Windows](https://git-scm.com/download/win)，在本项目目录：

   ```bash
   git init && git add -A && git commit -m "Melo 0.1.0"
   git branch -M main
   git remote add origin https://github.com/<你的用户名>/melo.git
   git push -u origin main
   ```

2. 仓库页 → **Actions** → **build-apk** → **Run workflow**。
3. 运行完（首次 20–40 分钟，之后走缓存几分钟）下载 `melo-debug-apk`。
4. 手机 USB 选择「传输文件 / MTP」，把 APK 拷进 `Download/`，在手机上点击安装，
   允许「安装未知来源应用」。

## 路 2：本机 WSL2（需要管理员权限 + 重启，约 1–2 小时）

```powershell
# 管理员 PowerShell
wsl --install -d Ubuntu
# 重启电脑，设置 Linux 用户名密码后：
```

```powershell
# 普通 PowerShell，在项目目录
powershell -ExecutionPolicy Bypass -File scripts\build_apk.ps1
```

脚本会进 WSL 装依赖、装 buildozer、构建，完成后打印 `bin\*.apk` 路径。
产物也可以直接 `adb install -r bin\melo-0.1.0-...-debug.apk` 装到手机。

## 路 3：手机上用 Termux 直接构建（不需要电脑，最慢）

适合没有管理员权限、也不想用 GitHub 的情况。手机装
[Termux](https://f-droid.org/packages/com.termux/)，然后：

```bash
pkg update && pkg install -y git python openjdk-17 clang make automake libtool
pip install buildozer==1.5.0 cython==0.29.36
git clone <你的仓库> melo && cd melo
buildozer android debug
```

在手机上构建要几个小时，且大项目容易因内存不足失败；只建议作为兜底。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| `Unknown option ...` / `Unknown token` | `buildozer.spec` 用了旧版键名；本项目已按 buildozer 1.5.0 的合法 token 核对过 |
| `Cython` 编译 pyjnius 失败 | 必须 `cython==0.29.36`，不能用 Cython 3 |
| 下载 NDK 超时 | 重跑 `buildozer android debug`，缓存会续上；或设代理后重试 |
| 手机装完打不开、闪退 | 用 `adb logcat | grep -i python` 看 Python 侧异常 |
| 安装被拒（`INSTALL_FAILED_...`） | 先卸载旧版：`adb uninstall org.melo.melo` |
| 想减半构建时间 | 把 `buildozer.spec` 的 `android.archs` 改成只有 `arm64-v8a` |
