# 4.2 管理器材 · 实施与验收

## 实测结果

| 项目 | 结果 |
| --- | --- |
| AC1 授权 | 未登录、普通学生和仅有审核权的员工无法读取器材管理页或新增、改名、停用、恢复。仅有器材管理权限的员工也无法读取或提交审核。两个写入入口均启用 CSRF。 |
| AC2 新增和改名 | 新器材默认启用，未配置时段时不出现在可约查询中。改名沿用 ID 和预约外键，学生原记录显示新名称。 |
| AC3 停用 | 隐藏已有空闲时段。已加载页面的有效 CSRF 提交与直接提交均返回 409，预约总数不变。原待审核、已通过记录保持，学生可查看。审核员仍可驳回旧预约，该器材停用期间仍不可约。 |
| AC4 恢复 | 在固定本地时间下，未来空闲和未来仅有驳回记录的时段可查询、可提交。待审核、已通过、已开始或结束的时段均不可提交，未配置的 ID 也被拒绝。 |
| ADR-09 并发 | 两个线程和独立连接同步在真实 SQLite 写入处。停用先获得写锁时，返回 302，提交随后返回 409，新增 0 条。提交先获得写锁时，两操作均返回 302，保留 1 条新预约，最终器材停用。 |
| 4.1 回归 | 与 4.2 及并发提交专项合计 11 项通过。全量 42 项通过，迁移一致性检查通过。 |

停用和恢复只更新启用字段。提交在事务中先用同一器材行的无值变更更新取得 SQLite 写锁，再核对器材启用、时段存在与开始时间；占位仍由原条件唯一索引保证。开始时间按项目的 Asia/Shanghai 本地时钟判断。

## 浏览器复现

在项目根目录按 README 安装依赖、建立独立 SQLite 文件并迁移和运行 `seed_demo`。在同一个 PowerShell 会话补充演示账号与未来时段：

```powershell
uv run --no-cache python manage.py shell -c "from django.contrib.auth import get_user_model; from django.contrib.auth.models import Permission; U=get_user_model(); m=U.objects.create_user('equipment-admin',password='LocalEquipment-2027!',is_staff=True); r=U.objects.create_user('review-admin',password='LocalReview-2027!',is_staff=True); m.user_permissions.add(Permission.objects.get(codename='manage_equipment')); r.user_permissions.add(Permission.objects.get(codename='review_reservation'))"
uv run --no-cache python manage.py shell -c "from datetime import time,timedelta; from django.utils.timezone import localdate; from inventory.models import Equipment,Slot; d=localdate()+timedelta(days=1); e=Equipment.objects.get(pk=1); [Slot.objects.get_or_create(equipment=e,date=d,start=time(h),end=time(h+1)) for h in (9,10,11)]; print(d)"
uv run --no-cache python manage.py runserver 127.0.0.1:8022 --noreload
```

1. 用 `equipment-admin` / `LocalEquipment-2027!` 打开[管理入口](http://127.0.0.1:8022/login?next=/management/equipment)。新增器材并核对其显示为启用。另开独立学生会话，确认该账号无法打开审核页，学生也无法打开管理页。
2. 用 `student-a` 登录，在查询页输入上面打印的日期，预约 Equipment 001 的 09:00、10:00 时段，保留一张仍显示 11:00 可约的查询标签页。用 `review-admin` 在 [审核入口](http://127.0.0.1:8022/login?next=/management/reservations) 通过 10:00 预约。
3. 器材管理员记下 Equipment 001 的 ID，改名并确认 ID 不变。学生的原记录显示新名称。再点「停用」，刷新查询应看不到该器材。回到旧查询标签页点击 11:00 的预约按钮，应该被拒绝。
4. 学生仍可看到 09:00 待审核和 10:00 已通过。审核员从待审核列表驳回 09:00 后，学生仍可见驳回和审核人。器材恢复前这些时段均不会重新出现。
5. 器材管理员点击「恢复」。如果目标日尚未来到，学生应看到 09:00 与 11:00 可约，10:00 仍被占用。尝试提交 09:00，应成功跳转到「我的预约」，保留原驳回记录。已开始和结束的时段由 AC4 自动化测试精确控制时钟复现。

专项与回归命令：

```powershell
uv run --no-cache python manage.py test inventory.test_equipment_management inventory.test_review_reservations inventory.test_concurrency
uv run --no-cache python manage.py test
uv run --no-cache python manage.py makemigrations --check --dry-run
```
