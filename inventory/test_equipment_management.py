from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from threading import Event
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection, connections
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from inventory.models import Equipment, Reservation, ReservationStatus, Slot, Student


class EquipmentManagementTests(TransactionTestCase):
    def setUp(self):
        users = get_user_model().objects
        self.student_user = users.create_user("student")
        self.student = Student.objects.create(user=self.student_user, name="Student", class_name="A")
        self.manager = users.create_user("manager", is_staff=True)
        self.reviewer = users.create_user("reviewer", is_staff=True)
        self.manager.user_permissions.add(Permission.objects.get(codename="manage_equipment"))
        self.reviewer.user_permissions.add(Permission.objects.get(codename="review_reservation"))
        self.equipment = Equipment.objects.create(name="Demo camera")
        self.day = timezone.localdate() + timedelta(days=1)
        self.slot = self.make_slot(9)
        self.list_url = reverse("manage-equipment")
        self.update_url = reverse("update-equipment", args=[self.equipment.pk])
        self.submit_url = reverse("submit-reservation")

    def make_slot(self, hour):
        return Slot.objects.create(
            equipment=self.equipment, date=self.day, start=time(hour), end=time(hour + 1)
        )

    def reservation(self, slot, status=ReservationStatus.PENDING):
        return Reservation.objects.create(
            slot=slot, student=self.student, status=status,
            reviewer="" if status == ReservationStatus.PENDING else "fixture-reviewer",
        )

    def test_ac1_management_and_review_permissions_are_independent(self):
        for user in (None, self.student_user, self.reviewer):
            with self.subTest(user=user):
                client = Client()
                if user:
                    client.force_login(user)
                self.assertNotContains(client.get(self.list_url), "Demo camera", status_code=403)
                self.assertEqual(client.post(self.list_url, {"name": "Unauthorized"}).status_code, 403)
                for action in ("rename", "disable", "restore"):
                    self.assertEqual(client.post(
                        self.update_url, {"action": action, "name": "Unauthorized"}
                    ).status_code, 403)
        self.assertEqual(list(Equipment.objects.values_list("name", "is_active")), [("Demo camera", True)])
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("review-queue")).status_code, 403)
        record = self.reservation(self.slot)
        self.assertEqual(self.client.post(
            reverse("review-reservation", args=[record.pk]), {"status": "approved"}
        ).status_code, 403)
        record.refresh_from_db()
        self.assertEqual(record.status, ReservationStatus.PENDING)

    def test_ac2_creation_rename_and_csrf(self):
        record = self.reservation(self.slot)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.manager)
        self.assertContains(client.get(self.list_url), "Demo camera")
        self.assertEqual(client.post(self.list_url, {"name": "New camera"}).status_code, 403)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        response = client.post(self.list_url, {"name": "New camera", "csrfmiddlewaretoken": token})
        self.assertRedirects(response, self.list_url, fetch_redirect_response=False)
        self.assertContains(client.get(self.list_url), "New camera")
        new_item = Equipment.objects.get(name="New camera")
        self.assertTrue(new_item.is_active)
        self.assertFalse(Slot.objects.filter(equipment=new_item).exists())
        self.assertEqual(client.post(self.update_url, {"action": "disable"}).status_code, 403)
        self.assertEqual(client.post(self.update_url, {
            "action": "rename", "name": "Renamed camera", "csrfmiddlewaretoken": token,
        }).status_code, 302)
        self.equipment.refresh_from_db()
        self.assertEqual(self.equipment.name, "Renamed camera")
        record.refresh_from_db()
        self.assertEqual(record.slot.equipment_id, self.equipment.pk)
        self.client.force_login(self.student_user)
        self.assertContains(self.client.get(reverse("my-reservations")), "Renamed camera")
        self.assertNotContains(
            self.client.get(reverse("availability"), {"date": self.day}), "New camera"
        )

    def test_ac3_disabled_equipment_keeps_records_and_can_be_reviewed(self):
        pending = self.reservation(self.make_slot(10))
        approved = self.reservation(self.make_slot(11), ReservationStatus.APPROVED)
        student = Client(enforce_csrf_checks=True)
        student.force_login(self.student_user)
        availability = reverse("availability")
        self.assertContains(student.get(availability, {"date": self.day}), "Demo camera")
        old_token = student.cookies[settings.CSRF_COOKIE_NAME].value
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(self.update_url, {"action": "disable"}).status_code, 302)
        self.assertNotContains(student.get(availability, {"date": self.day}), "Demo camera")
        for client, data in (
            (student, {"csrfmiddlewaretoken": old_token}),
            (Client(), {}),
        ):
            client.force_login(self.student_user)
            self.assertEqual(client.post(self.submit_url, {"slot_id": self.slot.pk, **data}).status_code, 409)
        self.assertEqual(Reservation.objects.count(), 2)
        pending.refresh_from_db()
        approved.refresh_from_db()
        self.assertEqual(pending.status, ReservationStatus.PENDING)
        self.assertEqual(approved.status, ReservationStatus.APPROVED)
        self.assertContains(student.get(reverse("my-reservations")), "Demo camera", count=2)
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.get(reverse("review-queue")), "Demo camera")
        self.assertEqual(self.client.post(
            reverse("review-reservation", args=[pending.pk]), {"status": "rejected"}
        ).status_code, 302)
        self.assertContains(student.get(reverse("my-reservations")), "审核人：reviewer")
        self.assertNotContains(student.get(availability, {"date": self.day}), "Demo camera")

    def test_ac4_restore_only_future_unoccupied_configured_slots(self):
        self.equipment.is_active = False
        self.equipment.save(update_fields=["is_active"])
        ended, started = self.make_slot(7), self.make_slot(8)
        pending, approved, rejected = self.make_slot(10), self.make_slot(11), self.make_slot(12)
        self.reservation(pending)
        self.reservation(approved, ReservationStatus.APPROVED)
        rejected_history = self.reservation(rejected, ReservationStatus.REJECTED)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(self.update_url, {"action": "restore"}).status_code, 302)
        self.client.force_login(self.student_user)
        now = timezone.make_aware(timezone.datetime.combine(self.day, time(8, 30)))
        with patch("inventory.eligibility.localtime", return_value=now):
            page = self.client.get(reverse("availability"), {"date": self.day})
            self.assertEqual(set(page.context["slots"]), {self.slot, rejected})
            for slot in (ended, started, pending, approved):
                self.assertEqual(self.client.post(self.submit_url, {"slot_id": slot.pk}).status_code, 409)
            self.assertEqual(self.client.post(self.submit_url, {"slot_id": 99999}).status_code, 400)
            for slot in (self.slot, rejected):
                self.assertEqual(self.client.post(self.submit_url, {"slot_id": slot.pk}).status_code, 302)
        rejected_history.refresh_from_db()
        self.assertEqual(rejected_history.status, ReservationStatus.REJECTED)

    def test_disable_and_submission_serialize_in_both_orders(self):
        manager, student = Client(), Client()
        manager.force_login(self.manager)
        student.force_login(self.student_user)
        for disable_first in (True, False):
            with self.subTest(disable_first=disable_first):
                Equipment.objects.filter(pk=self.equipment.pk).update(is_active=True)
                Reservation.objects.all().delete()
                first_has_lock, second_at_write = Event(), Event()

                def submit():
                    return student.post(self.submit_url, {"slot_id": self.slot.pk})

                def disable():
                    return manager.post(self.update_url, {"action": "disable"})

                def run(request, first):
                    def synchronize(execute, sql, params, many, context):
                        if not sql.startswith('UPDATE "inventory_equipment"'):
                            return execute(sql, params, many, context)
                        if first:
                            result = execute(sql, params, many, context)
                            first_has_lock.set()
                            self.assertTrue(second_at_write.wait(5))
                            return result
                        second_at_write.set()
                        return execute(sql, params, many, context)

                    try:
                        with connection.execute_wrapper(synchronize):
                            return request().status_code
                    finally:
                        connections.close_all()

                order = (disable, submit) if disable_first else (submit, disable)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    first = pool.submit(run, order[0], True)
                    self.assertTrue(first_has_lock.wait(5))
                    second = pool.submit(run, order[1], False)
                    self.assertEqual(first.result(), 302)
                    self.assertEqual(second.result(), 409 if disable_first else 302)
                self.assertEqual(Reservation.objects.count(), 0 if disable_first else 1)
                self.equipment.refresh_from_db()
                self.assertFalse(self.equipment.is_active)

    def test_create_with_first_slot_is_visible_and_bookable(self):
        self.client.force_login(self.manager)
        response = self.client.post(self.list_url, {
            "name": "New projector", "date": self.day, "start": "13:00", "end": "14:00",
        })
        self.assertRedirects(response, self.list_url)
        slot = Slot.objects.get(equipment__name="New projector")
        self.client.force_login(self.student_user)
        self.assertContains(self.client.get(reverse("availability"), {"date": self.day}), "New projector")
        self.assertEqual(self.client.post(self.submit_url, {"slot_id": slot.pk}).status_code, 302)

    def test_incomplete_or_invalid_first_slot_creates_nothing(self):
        self.client.force_login(self.manager)
        for fields in (
            {"date": self.day, "start": "13:00"},
            {"date": self.day, "start": "14:00", "end": "13:00"},
            {"date": self.day - timedelta(days=2), "start": "13:00", "end": "14:00"},
        ):
            with self.subTest(fields=fields):
                response = self.client.post(self.list_url, {"name": "Invalid projector", **fields})
                self.assertEqual(response.status_code, 400)
                self.assertFalse(Equipment.objects.filter(name="Invalid projector").exists())

    def test_add_slot_after_creation_enforces_role_and_rejects_overlap(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(self.list_url, {"name": "New projector"}).status_code, 302)
        equipment = Equipment.objects.get(name="New projector")
        url = reverse("add-equipment-slot", args=[equipment.pk])
        self.assertContains(self.client.get(self.list_url), "尚未配置时段")
        payload = {"date": self.day, "start": "13:00", "end": "14:00"}
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, payload).status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(url, payload).status_code, 302)
        response = self.client.post(url, {**payload, "start": "13:30"})
        self.assertContains(response, "已有时段重叠", status_code=400)
        self.assertEqual(Slot.objects.filter(equipment=equipment).count(), 1)
