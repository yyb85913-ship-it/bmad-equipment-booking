# 故事 1.4 日期查询性能验收

## 环境与计时

2026-11-22，Windows 10.0.26200，AMD Ryzen 7 H 255，uv 0.13.9，Python 3.14.7，Django 5.2.19，SQLite 3.50.4，Playwright 1.65.2，Microsoft Edge 157.0.4341.60（无头模式）。Django 开发服务位于同机回环地址 `http://127.0.0.1:8015`。沿用 README 的安装、迁移及 `seed_demo` 命令，使用独立新库 `demo-3696a5a3-7028-41a3-aaf6-406a60bcb68d.sqlite3`，用 ORM 确认 **100 件器材、1,000 条预约**。

在同一个浏览器页面和 `student-a` 登录会话内，按日期顺序串行提交 20 次。登录及填日期在计时窗外。从调用「查询」按钮的点击开始，以单调计时器计至新页面 DOMContentLoaded 后经过两个浏览器动画帧。该口径包含点击调度、请求、服务端查询与渲染以及浏览器呈现机会。每轮计时后核对 HTTP 200、查询日期、已登录状态、器材名称、时段及应有的空结果提示。未单独预热日期查询。

## AC1 逐次结果

| 日期 | 耗时（毫秒） | 预期器材数 | 显示器材数 | 结果 |
| --- | ---: | ---: | ---: | --- |
| 2027-01-01 | 125.05 | 33 | 33 | 正常 |
| 2027-01-02 | 126.72 | 33 | 33 | 正常 |
| 2027-01-03 | 130.21 | 34 | 34 | 正常 |
| 2027-01-04 | 146.49 | 33 | 33 | 正常 |
| 2027-01-05 | 127.99 | 33 | 33 | 正常 |
| 2027-01-06 | 132.13 | 34 | 34 | 正常 |
| 2027-01-07 | 132.80 | 33 | 33 | 正常 |
| 2027-01-08 | 136.25 | 33 | 33 | 正常 |
| 2027-01-09 | 131.65 | 34 | 34 | 正常 |
| 2027-01-10 | 137.93 | 33 | 33 | 正常 |
| 2027-01-11 | 130.81 | 0 | 0 | 正常 |
| 2027-01-12 | 128.08 | 0 | 0 | 正常 |
| 2027-01-13 | 135.70 | 0 | 0 | 正常 |
| 2027-01-14 | 120.24 | 0 | 0 | 正常 |
| 2027-01-15 | 150.55 | 100 | 100 | 正常 |
| 2027-01-16 | 119.36 | 0 | 0 | 正常 |
| 2027-01-17 | 132.59 | 0 | 0 | 正常 |
| 2027-01-18 | 130.66 | 0 | 0 | 正常 |
| 2027-01-19 | 134.96 | 0 | 0 | 正常 |
| 2027-01-20 | 128.30 | 0 | 0 | 正常 |

**20/20 正常且不超过 2 秒**，达标要求为至少 19/20。最短 119.36 毫秒，最长 150.55 毫秒。

## AC2 与回归

同一账号、同一日期、同一查询入口，将当天有空闲时段的器材从 1 件增加到 11 件。自动化测试核对两次实际渲染的器材数量，并对比完整 HTTP 请求中执行的 SQL 语句数。两次 SQL 次数一致。全量 32 项通过，迁移一致性通过。

## 复现

按 [README](../../README.md) 的 PowerShell 初始化步骤生成新库，在启动命令前执行：

```powershell
uv pip install --target $env:PYTHONPATH playwright==1.65.2
uv run --no-cache python manage.py shell -c "from inventory.models import Equipment,Reservation; assert Equipment.objects.count()==100 and Reservation.objects.count()==1000"
uv run --no-cache python manage.py runserver 127.0.0.1:8015 --noreload
```

保留该服务，在项目根目录的另一个 PowerShell 会话执行：

```powershell
$env:Path = "D:\Tools\uv;$env:Path"
$env:TEMP = $env:TMP = Join-Path $PWD ".bmad-uv-tmp"
$env:PYTHONPATH = Join-Path $env:TEMP "demo-deps"
uv run --no-cache python scripts/check_availability_performance.py
uv run --no-cache python manage.py test inventory.test_availability -v 2
uv run --no-cache python manage.py test
uv run --no-cache python manage.py makemigrations --check --dry-run
```

浏览器脚本使用本机已安装的 Microsoft Edge。冲刺核对结果为冲刺 1 的 8 个排期条目和冲刺 2 的 6 个排期条目均已完成，含跨冲刺的 3.1 共 13 张唯一故事卡，3 个史诗均已完成。
