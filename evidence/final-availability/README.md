# 最终版日期查询性能复测

2026-12-12（Asia/Shanghai）。使用同一个独立新 SQLite 文件，初始化后核对 100 件器材、1,000 条预约。两轮各自建立新的 Edge 会话，以 student-a 登录，计时期间只查询。环境、基线提交和新增模板哈希见 [environment.txt](environment.txt)，已跟踪的实现与测试脚本差异见 [worktree.patch](worktree.patch)。[旧版验收](../../_bmad-output/implementation-artifacts/story-1-4-acceptance.md)保留为历史证据。

从调用查询按钮点击开始，计至新页面 DOMContentLoaded 后经过两个动画帧。登录、填日期和结果核对在计时窗外。逐次核对 HTTP 200、当前日期、学生会话、器材顺序、时段及应有的空结果提示。

| 测试 | 实测结果 | 原始记录 |
| --- | --- | --- |
| 桌面 1280×900，2027-01-01 至 01-20 | 20/20 次正确且 ≤ 2 秒，105.22–206.43 毫秒，达到至少 19/20 的门槛 | [桌面逐次数据](desktop.txt) |
| 窄屏 390×844，2027-01-15 连查五次 | 每次正确显示 100 件器材，依次为 223.51、117.30、127.11、139.54、142.01 毫秒，无需扩展 | [窄屏逐次数据](narrow.txt) |
| 窄屏操作 | 无横向溢出，定位到 Equipment 099，预约按钮与提交前提示均可见，Tab 焦点轮廓可见 | [窄屏验证输出](narrow.txt) |
| 查询专项 | 4 项通过，包括 SQL 次数回归 | [测试输出](query-tests.txt) |

## 复现命令

在项目根目录打开 PowerShell，按 [README](../../README.md) 初始化新库。在启动服务前确认数量，并安装计时所需依赖。使用已安装的 Microsoft Edge。

```powershell
uv pip install --target $env:PYTHONPATH playwright==1.65.2
uv run --no-cache python manage.py shell -c "from inventory.models import Equipment,Reservation; assert Equipment.objects.count()==100 and Reservation.objects.count()==1000"
uv run --no-cache python manage.py runserver 127.0.0.1:8020 --noreload
```

在第二个 PowerShell 会话中，从项目根目录执行：

```powershell
$env:Path = "D:\Tools\uv;$env:Path"
$env:TEMP = $env:TMP = Join-Path $PWD ".bmad-uv-tmp"
$env:PYTHONPATH = Join-Path $env:TEMP "demo-deps"
uv run --no-cache python scripts/check_availability_performance.py --base-url http://127.0.0.1:8020 --width 1280 --height 900
uv run --no-cache python scripts/check_availability_performance.py --base-url http://127.0.0.1:8020 --width 390 --height 844 --long-list-smoke
uv run --no-cache python manage.py test inventory.test_availability -v 2
```

窄屏若出现超时或异常，去掉 `--long-list-smoke` 后用同一视口跑完整 20 次，并保留初轮结果供排查。
