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

启动后先在当前 PowerShell 确认出现 `Starting development server at http://127.0.0.1:8014/`，再打开登录页。若提示端口已被占用，或在 Windows 上提示无权访问该端口，先检查是否已有旧服务在监听。若有，可在旧服务的终端按 Ctrl+C 停止它，再重跑最后一行启动命令。也可把最后一行的 `8014` 改成空闲端口（例如 `8017`），确认启动输出显示新端口，并将下文浏览器链接中的端口一并替换。只看到浏览器能打开旧地址，无法确认访问的是这次启动的新库。

初始化应显示 100 件器材、1,000 条预约和两个学生账号。演示账号仅供本地使用。

| 学生 | 用户名 | 密码 |
| --- | --- | --- |
| A（学生甲） | `student-a` | `LocalDemo-2027!` |
| B（学生乙） | `student-b` | `LocalDemo-2027!` |

## 浏览器验收

1. 打开[学生登录](http://127.0.0.1:8014/login)，用 A 登录。
2. 在[日期查询](http://127.0.0.1:8014/availability?date=2027-01-15)找到 **Equipment 001** 的 **09:00–10:00**。提交前先查看「预约」按钮旁的提示：「提交后，该时段会立即被占用。待审核预约不能自行撤回或自动释放。管理员驳回后，器材启用且时段尚未开始时可重新预约。」确认后点击「预约」。
3. 页面跳转到[我的预约](http://127.0.0.1:8014/my-reservations)。默认「全部」列表显示新建的待审核预约。切换到[待审核](http://127.0.0.1:8014/my-reservations?status=pending)仍能看到该记录。
4. 可切换「通过」和「驳回」验证各自只显示相应状态。访问[未知状态](http://127.0.0.1:8014/my-reservations?status=unknown)可检查回退提示和全部本人记录。
5. 在独立浏览器会话中用 B 登录，查看默认和「待审核」列表。两处均应看不到 A 在 2027-01-15 新增的记录。再次查询可用时段，该时段应已移除。

要重新演示同一空闲时段，停止服务并从第一段命令重新启动，使用新库。

## 管理员演示

按上文初始化独立演示库。管理员账号需要按验收报告创建并授权。审核预约和管理器材使用不同权限，可以用两个独立浏览器会话演示。

- **预约审核**：登录地址为 /login?next=/management/reservations。先用学生账号提交一笔预约，再用审核员账号通过或驳回，在学生的「我的预约」核对结果和审核人。[账号创建和审核复现](_bmad-output/implementation-artifacts/story-4-1-acceptance.md)
- **器材管理**：登录地址为 /login?next=/management/equipment。按验收报告配置未来时段，再演示新增、改名、停用和恢复。停用后学生不能新约，但仍可查看旧记录。恢复后只有尚未开始且未被占用的已配置时段可约。[账号创建、未来时段配置和端到端复现](_bmad-output/implementation-artifacts/story-4-2-acceptance.md)

录屏专用校园数据的初始化、账号和操作顺序见[录屏演示指南](recording-demo.md)。

## 个人分工

本项目为个人课程作业。我负责确认需求、作出取舍、操作实验 A 和实验 B，并核对验收结果。

## AI 使用声明

本项目使用 Codex 协助起草指令、编写文档、实现代码和评审。实验 A 两组及项目其他阶段均使用 GPT-6.2 Sol（轻度）。
