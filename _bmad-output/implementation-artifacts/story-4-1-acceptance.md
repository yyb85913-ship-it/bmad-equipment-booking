# 4.1 管理员审核预约 · 实施与验收

## 范围依据

AI 原建议是第一版维持学生端，用预置数据展示审核结果。实际演示后，交付者决定把管理员审核和器材管理纳入交付扩展，使新提交的预约可由管理员实际处理。本次完成 FR-07 和 ADR-08 的审核部分。器材管理安排在 4.2。

## 本地演示

按根目录 README 在 PowerShell 中安装依赖，创建独立空库并运行迁移及 `seed_demo`。迁移完成后、启动服务前，用以下命令创建专用本地演示管理员：

```powershell
uv run --no-cache python manage.py shell -c "from django.contrib.auth import get_user_model; from django.contrib.auth.models import Permission; u=get_user_model().objects.create_user('review-admin',password='LocalReview-2027!',is_staff=True); u.user_permissions.add(Permission.objects.get(content_type__app_label='inventory',codename='review_reservation'))"
uv run --no-cache python manage.py runserver 127.0.0.1:8021 --noreload
```

1. 学生用 `student-a` / `LocalDemo-2027!` 在 [登录页](http://127.0.0.1:8021/login) 登录。查 2027-01-15，分别预约 Equipment 001、002 的 09:00–10:00。
2. 在独立浏览器会话中打开[管理员登录入口](http://127.0.0.1:8021/login?next=/management/reservations)，用 `review-admin` / `LocalReview-2027!` 登录。只定位 2027-01-15 的两条新记录，对 001 点「通过」，对 002 点「驳回」。
3. 回学生的「我的预约」，核对两条原记录的结果与审核人 `review-admin`。重新查询，001 不再出现，002 可再次预约。以学生会话直访 `/management/reservations`，应返回 403。

## 实测证据

| 验收 | 结果 |
| --- | --- |
| AC1 | 未登录、普通学生和无审核授权的员工读写均返回 403，记录原值保持。授权管理员缺少 CSRF 的 POST 同样被拒绝。Edge 实测学生直接访问审核列表收到 403。 |
| AC2 | 通过后仍占位。学生能看到「通过」和当前管理员。伪造审核人和身份参数未生效。Edge 验证了新提交预约通过后从日期结果中消失。 |
| AC3 | 驳回保留原记录和审核人。Edge 上 Equipment 002 重新出现，学生成功再次预约。 |
| AC4 | 两个独立会话和数据库线程在 UPDATE 前同步提交相反结果，收到一个 302 和一个 409。随后再次提交仍收到 409，首次结果和审核人保留。 |

全量测试 37 项通过，迁移一致性检查无待生成迁移。专项命令：

```powershell
uv run --no-cache python manage.py test inventory.test_review_reservations -v 2
uv run --no-cache python manage.py test
uv run --no-cache python manage.py makemigrations --check --dry-run
```
