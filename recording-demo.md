# 校园器材录屏操作表

在项目根目录打开 PowerShell。每次执行都会使用一个新的 SQLite 文件。沿用本机的 Python 3.14 和 uv。

```powershell
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { $env:Path = "D:\Tools\uv;$env:Path" }
$env:TEMP = $env:TMP = Join-Path $PWD ".bmad-uv-tmp"
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
$env:PYTHONPATH = Join-Path $env:TEMP "demo-deps"
$env:BOOKING_DB_PATH = Join-Path $env:TEMP "campus-recording-$([guid]::NewGuid()).sqlite3"

uv pip install --target $env:PYTHONPATH -r requirements.txt
uv run --no-cache python manage.py migrate --noinput
uv run --no-cache python manage.py seed_recording
uv run --no-cache python manage.py runserver 127.0.0.1:8025 --noreload
```

使用命令输出的「录屏日期」，即运行日次日（Asia/Shanghai）。初始有 10 件器材、12 个时段、3 条预约。三种角色请用独立的浏览器会话，避免登录覆盖。演示密码均为 `CampusDemo-2027!`，仅供本地使用。

| 角色 | 账号 | 登录入口 |
| --- | --- | --- |
| 林晓 · 数媒 2401 | `campus-student` | [学生登录](http://127.0.0.1:8025/login) |
| 审核员 | `campus-reviewer` | [审核登录](http://127.0.0.1:8025/login?next=/management/reservations) |
| 器材管理员 | `campus-equipment` | [器材管理登录](http://127.0.0.1:8025/login?next=/management/equipment) |

| 步骤 | 操作 | 应看到 |
| --- | --- | --- |
| 1 | 林晓查询录屏日期。找到「索尼微单相机 A」的 **10:00–11:00**，点击该时段的「预约」。 | 跳转「我的预约」，出现该时段的新「待审核」记录。再次查询时该时段消失，同器材的 14:00–15:00 仍可约。 |
| 2 | 审核员在「待审核预约」找到同日期、同器材、**10:00–11:00**、申请人林晓的记录，点「驳回」。 | 返回待审核列表，该条记录离开列表。摄影三脚架的预置待审核记录仍在。 |
| 3 | 林晓刷新「我的预约」，可选「驳回」筛选。再查录屏日期，找到相机 **10:00–11:00**。 | 本人记录显示「驳回」和审核人 `campus-reviewer`。相机的同一时段重新出现预约按钮。录屏如需展示重新提交，可再点一次。 |
| 4 | 林晓先查看「无线领夹麦克风套装」在录屏日期 **09:00–10:00** 的既有通过记录。另保留当天查询页，确认同器材 **15:00–16:00** 当前可约。 | 在本人列表能看到旧记录，在查询页能看到 15:00–16:00。 |
| 5 | 器材管理员找到「无线领夹麦克风套装」，点「停用」。林晓重新查询同一天，并刷新「我的预约」。可在未刷新的旧查询标签点击 **15:00–16:00** 验证拒绝。 | 管理页显示「停用」。新查询不再显示该器材，旧页提交被拒且无新增预约；09:00–10:00 的原通过记录仍可查看。 |
| 6 | 器材管理员点击同一器材的「恢复」。林晓重新查询录屏日期。 | 管理页显示「启用」，**15:00–16:00** 再次可约。**09:00–10:00** 仍被原通过记录占用。 |

需要从头再录时，停止录屏服务并重新执行初始化命令。原有 `seed_demo` 继续用于 100 件器材、1,000 条预约的性能与验收数据。
