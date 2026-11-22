# 器材预约系统

## 从空库启动演示

在项目根目录使用 PowerShell。需要 Python 3.14 和 uv。如果 uv 已在 PATH 中，可省略第一行。这套命令每次生成一个新的 SQLite 文件。

```powershell
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { $env:Path = "D:\Tools\uv;$env:Path" }
$env:TEMP = $env:TMP = Join-Path $PWD ".bmad-uv-tmp"
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
$env:PYTHONPATH = Join-Path $env:TEMP "demo-deps"
$env:BOOKING_DB_PATH = Join-Path $env:TEMP "demo-$([guid]::NewGuid()).sqlite3"

uv pip install --target $env:PYTHONPATH -r requirements.txt
uv run --no-cache python manage.py migrate --noinput
uv run --no-cache python manage.py seed_demo
uv run --no-cache python manage.py runserver 127.0.0.1:8014 --noreload
```

初始化应显示 100 件器材、1,000 条预约和两个学生账号。演示账号仅供本地使用。

| 学生 | 用户名 | 密码 |
| --- | --- | --- |
| A（学生甲） | `student-a` | `LocalDemo-2027!` |
| B（学生乙） | `student-b` | `LocalDemo-2027!` |

## 浏览器验收

1. 打开[学生登录](http://127.0.0.1:8014/login)，用 A 登录。
2. 在[日期查询](http://127.0.0.1:8014/availability?date=2027-01-15)找到 **Equipment 001** 的 **09:00–10:00**，点击「预约」。
3. 页面跳转到[我的预约](http://127.0.0.1:8014/my-reservations)。默认「全部」列表显示新建的待审核预约。切换到[待审核](http://127.0.0.1:8014/my-reservations?status=pending)仍能看到该记录。
4. 可切换「通过」和「驳回」验证各自只显示相应状态。访问[未知状态](http://127.0.0.1:8014/my-reservations?status=unknown)可检查回退提示和全部本人记录。
5. 在独立浏览器会话中用 B 登录，查看默认和「待审核」列表。两处均应看不到 A 在 2027-01-15 新增的记录。再次查询可用时段，该时段应已移除。

要重新演示同一空闲时段，停止服务并从第一段命令重新启动，使用新库。
